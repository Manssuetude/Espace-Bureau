"""Service d'envoi des mails de l'EB (EB-018) : tout mail de l'app passe par `send_mail` ou `send_mails`.

- RESEND_API_KEY et RESEND_FROM_EMAIL renseignés : envoi par Resend, compté dans le quota du jour.
- Sinon, en local seulement (ENVIRONMENT=development et hors Vercel) : le mail s'affiche dans la
  console du serveur, pour tester sans compte Resend.
- Sinon : rien ne part. Le code de connexion répond alors 503 `envoi_indisponible`.

Hors production, seuls les domaines d'EMAIL_ALLOWED_DOMAINS reçoivent des mails : la base de dev a des
membres. Les logs disent quel envoi a échoué, jamais l'adresse ni le contenu.
"""

import logging
import os
import time
from enum import Enum
from uuid import UUID

import httpx

from app.core.config import get_settings
from app.core.errors import ApiError
from app.modules.socle.email_template import LOGO, LOGO_ID, SENDER, Mail

logger = logging.getLogger(__name__)

RESEND_URL = "https://api.resend.com/emails"
# Un appel par mail : l'envoi groupé de Resend refuse les pièces jointes, donc le logo. Limite de 10
# appels par seconde, partagée avec l'Espace Membre : l'EB reste à 5 au plus.
PAUSE_SECONDS = 0.2
RETRY_SECONDS = 1
# Une fonction Vercel s'arrête à 60 secondes : l'envoi s'arrête avant, pour noter chaque résultat.
SENDING_SECONDS = 35
# Offre gratuite de Resend, partagée avec l'Espace Membre. La réserve garde de quoi se connecter
# (code par mail) après un envoi groupé, en attendant le garde-fou commun (COM-014).
DAILY_QUOTA = 100
LOGIN_RESERVE = 20
# Hors production, quand EMAIL_ALLOWED_DOMAINS est vide : un oubli n'écrit jamais aux membres.
DEFAULT_TEST_DOMAINS = "manssuetude.com,resend.dev"
TIMEOUT_SECONDS = 10


class DeliveryMode(Enum):
    RESEND = "resend"
    CONSOLE = "console"
    UNAVAILABLE = "unavailable"


class MailStatus(Enum):
    """`value` : valeur de public.notifications.email_status."""

    SENT = "sent"
    SKIPPED = "none"  # domaine non autorisé hors production : aucun mail prévu, pas une erreur
    FAILED = "failed"


def sending_unavailable() -> ApiError:
    return ApiError(503, "envoi_indisponible", "L'envoi du code est indisponible pour le moment.")


def is_local() -> bool:
    """Poste de développement : ENVIRONMENT=development et pas sur Vercel (qui pose VERCEL)."""
    return get_settings().environment == "development" and not os.environ.get("VERCEL")


def delivery_mode() -> DeliveryMode:
    settings = get_settings()
    if settings.resend_api_key and settings.resend_from_email:
        return DeliveryMode.RESEND
    if is_local():
        return DeliveryMode.CONSOLE
    return DeliveryMode.UNAVAILABLE


def may_receive(email: str) -> bool:
    """Toujours vrai en production, où EMAIL_ALLOWED_DOMAINS n'est jamais lue. Domaine exact."""
    settings = get_settings()
    if settings.environment.strip().lower() == "production":
        return True
    raw = settings.email_allowed_domains.strip() or DEFAULT_TEST_DOMAINS
    allowed = {domain.strip().lower().lstrip("@") for domain in raw.split(",") if domain.strip()}
    return email.strip().rpartition("@")[2].lower() in allowed


def send_mail(mail: Mail, purpose: str) -> MailStatus:
    """Un mail à une personne. `purpose` complète « Envoi … » dans les logs."""
    return send_mails([mail], purpose)[0]


def send_mails(mails: list[Mail], purpose: str) -> list[MailStatus]:
    """Un mail par personne, l'un après l'autre. Donne le résultat de chacun, dans le même ordre."""
    mode = delivery_mode()
    if mode is DeliveryMode.CONSOLE:
        for mail in mails:
            print(f"[mail] {mail.subject}\n{mail.text}", flush=True)  # noqa: T201 : local seulement
        return [MailStatus.SENT] * len(mails)
    if mode is DeliveryMode.UNAVAILABLE:
        logger.warning("Envoi %s impossible : Resend non configuré.", purpose)
        return [MailStatus.FAILED] * len(mails)
    allowed = [index for index, mail in enumerate(mails) if may_receive(mail.to)]
    if len(allowed) < len(mails):
        logger.info("Envoi %s : %s mails écartés (EMAIL_ALLOWED_DOMAINS).", purpose, len(mails) - len(allowed))
    statuses = [MailStatus.SKIPPED] * len(mails)
    deadline = time.monotonic() + SENDING_SECONDS
    for position, index in enumerate(allowed):
        if time.monotonic() > deadline:
            logger.warning("Envoi %s arrêté : trop long, %s mails non partis.", purpose, len(allowed) - position)
            for late in allowed[position:]:
                statuses[late] = MailStatus.FAILED
            break
        if position:
            time.sleep(PAUSE_SECONDS)
        statuses[index] = MailStatus.SENT if _post(mails[index], purpose) else MailStatus.FAILED
    if MailStatus.SENT in statuses:
        count_sent_emails(statuses.count(MailStatus.SENT))
    return statuses


def _payload(mail: Mail) -> dict[str, object]:
    sender = get_settings().resend_from_email
    return {
        "from": sender if "<" in sender else f"{SENDER} <{sender}>",
        "to": [mail.to],
        "subject": mail.subject,
        "text": mail.text,
        "html": mail.html,
        "attachments": [
            {"filename": "logo.png", "content": LOGO, "content_type": "image/png", "content_id": LOGO_ID},
        ],
    }


def _post(mail: Mail, purpose: str) -> bool:
    """Un appel à Resend, refait une fois si l'équipe a dépassé sa limite d'appels par seconde."""
    headers = {"Authorization": f"Bearer {get_settings().resend_api_key}"}
    try:
        response = httpx.post(RESEND_URL, headers=headers, json=_payload(mail), timeout=TIMEOUT_SECONDS)
        if response.status_code == 429:
            time.sleep(RETRY_SECONDS)
            response = httpx.post(RESEND_URL, headers=headers, json=_payload(mail), timeout=TIMEOUT_SECONDS)
    except httpx.HTTPError:
        logger.warning("Envoi %s échoué : Resend n'a pas répondu.", purpose)
        return False
    if response.status_code >= 300:
        logger.warning("Envoi %s refusé par Resend (statut %s).", purpose, response.status_code)
        return False
    return True


def emails_left_today() -> int:
    """Mails qu'un envoi groupé peut encore utiliser aujourd'hui, réserve de connexion déduite."""
    from app.core import database
    from app.modules.socle.login_repositories import LoginRepository

    if database.engine is None:
        return 0
    try:
        with database.engine.connect() as connection:
            used = LoginRepository(connection).emails_used_today()
    except Exception:  # noqa: BLE001 : l'écriture qui précède est déjà enregistrée
        logger.warning("Compteur de mails du jour illisible : envoi groupé suspendu.")
        return 0
    return max(0, DAILY_QUOTA - LOGIN_RESERVE - used)


def count_sent_emails(count: int) -> None:
    """Compteur Resend du jour (décision 0010). Ne fait jamais échouer un envoi."""
    from app.core import database
    from app.modules.socle.login_repositories import LoginRepository

    if database.engine is None:
        return
    try:
        with database.engine.begin() as connection:
            LoginRepository(connection).count_sent_email(count)
    except Exception:  # noqa: BLE001
        logger.warning("Compteur de mails du jour non incrémenté.")


def record_statuses(statuses: list[tuple[UUID, MailStatus]]) -> None:
    """Note le résultat sur chaque notification. Ne fait jamais échouer l'action déjà enregistrée."""
    from app.core import database
    from app.modules.socle.notifications_repositories import NotificationRepository

    if database.engine is None:
        return
    try:
        with database.engine.begin() as connection:
            notifications = NotificationRepository(connection)
            for notification_id, status in statuses:
                notifications.set_email_status(notification_id, status.value)
    except Exception:  # noqa: BLE001
        logger.warning("Statut des mails non enregistré sur les notifications.")
