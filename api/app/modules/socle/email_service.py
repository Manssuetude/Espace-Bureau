"""Envoi du code de connexion (EB-006) : Resend, ou la console du serveur en local.

- RESEND_API_KEY et RESEND_FROM_EMAIL renseignés : envoi par Resend.
- Sinon, en local seulement (ENVIRONMENT=development et hors Vercel) : le code s'affiche dans la
  console du serveur, pour tester sans compte Resend.
- Sinon : l'envoi est refusé (503 `envoi_indisponible`), y compris sur l'EB de dev déployée.

Ni l'adresse complète ni le code ne vont dans les logs, sauf le code en console locale.
"""

import logging
import os
from dataclasses import dataclass
from enum import Enum

import httpx

from app.core.config import get_settings
from app.core.errors import ApiError

logger = logging.getLogger(__name__)

RESEND_URL = "https://api.resend.com/emails"
RESEND_BATCH_URL = f"{RESEND_URL}/batch"
MAX_PER_BATCH = 100
# Offre gratuite de Resend, partagée avec l'Espace Membre. La réserve garde de quoi se connecter
# (code par mail) après un envoi groupé, en attendant le garde-fou commun (COM-014).
DAILY_QUOTA = 100
LOGIN_RESERVE = 20
# Hors production, un envoi groupé ne part que vers ces domaines : la base de dev a des membres.
TEST_DOMAINS = ("manssuetude.com", "resend.dev")
TIMEOUT_SECONDS = 10
SUBJECT = "Ton code de connexion à l'Espace Bureau"


@dataclass(frozen=True)
class Mail:
    to: str
    subject: str
    text: str
    html: str


class DeliveryMode(Enum):
    RESEND = "resend"
    CONSOLE = "console"
    UNAVAILABLE = "unavailable"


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


def _bodies(code: str) -> tuple[str, str]:
    text = (
        f"Ton code de connexion à l'Espace Bureau : {code}\n\n"
        "Il est valable 10 minutes et ne sert qu'une fois. "
        "Si tu n'as rien demandé, ignore ce message."
    )
    html = (
        "<p>Ton code de connexion à l'Espace Bureau :</p>"
        f'<p style="font-size:24px;font-weight:bold;letter-spacing:4px">{code}</p>'
        "<p>Il est valable 10 minutes et ne sert qu'une fois. "
        "Si tu n'as rien demandé, ignore ce message.</p>"
    )
    return text, html


def send_email(to: str, subject: str, text: str, html: str | None, purpose: str) -> bool:
    """Envoi par Resend. `purpose` sert aux logs, qui ne contiennent ni l'adresse ni le contenu."""
    settings = get_settings()
    payload: dict[str, object] = {"from": settings.resend_from_email, "to": [to], "subject": subject, "text": text}
    if html is not None:
        payload["html"] = html
    try:
        response = httpx.post(
            RESEND_URL,
            headers={"Authorization": f"Bearer {settings.resend_api_key}"},
            json=payload,
            timeout=TIMEOUT_SECONDS,
        )
    except httpx.HTTPError:
        logger.warning("Envoi %s échoué : Resend injoignable.", purpose)
        return False
    if response.status_code >= 300:
        logger.warning("Envoi %s refusé par Resend (statut %s).", purpose, response.status_code)
        return False
    return True


def deliver_email(to: str, subject: str, text: str, html: str, purpose: str) -> bool:
    """Mail à un membre : Resend, ou la console en local. Faux si l'envoi est indisponible ou échoue."""
    mode = delivery_mode()
    if mode is DeliveryMode.CONSOLE:
        print(f"[mail] {subject}\n{text}", flush=True)  # noqa: T201 : local seulement
        return True
    if mode is DeliveryMode.UNAVAILABLE:
        logger.warning("Envoi %s impossible : Resend non configuré.", purpose)
        return False
    return send_email(to, subject, text, html, purpose)


def _may_receive(email: str) -> bool:
    return get_settings().environment == "production" or email.rpartition("@")[2].lower() in TEST_DOMAINS


def _send_batch(mails: list[Mail], purpose: str) -> list[bool]:
    """Un appel à Resend. Une adresse refusée n'empêche pas les autres (validation permissive)."""
    settings = get_settings()
    try:
        response = httpx.post(
            RESEND_BATCH_URL,
            headers={"Authorization": f"Bearer {settings.resend_api_key}", "x-batch-validation": "permissive"},
            json=[
                {
                    "from": settings.resend_from_email,
                    "to": [mail.to],
                    "subject": mail.subject,
                    "text": mail.text,
                    "html": mail.html,
                }
                for mail in mails
            ],
            timeout=TIMEOUT_SECONDS,
        )
        if response.status_code >= 300:
            logger.warning("Envoi %s refusé par Resend (statut %s).", purpose, response.status_code)
            return [False] * len(mails)
        refused = {error["index"] for error in response.json().get("errors") or []}
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        logger.warning("Envoi %s échoué : réponse de Resend absente ou illisible.", purpose)
        return [False] * len(mails)
    if refused:
        logger.warning("Envoi %s : %s adresses refusées par Resend.", purpose, len(refused))
    return [index not in refused for index in range(len(mails))]


def deliver_batch(mails: list[Mail], purpose: str) -> list[bool]:
    """Envoi groupé, compté dans le quota du jour. Dit pour chaque mail s'il est parti."""
    mode = delivery_mode()
    if mode is DeliveryMode.CONSOLE:
        for mail in mails:
            print(f"[mail] {mail.subject}\n{mail.text}", flush=True)  # noqa: T201 : local seulement
        return [True] * len(mails)
    if mode is DeliveryMode.UNAVAILABLE:
        logger.warning("Envoi %s impossible : Resend non configuré.", purpose)
        return [False] * len(mails)
    allowed = [index for index, mail in enumerate(mails) if _may_receive(mail.to)]
    sent = [False] * len(mails)
    for start in range(0, len(allowed), MAX_PER_BATCH):
        chunk = allowed[start : start + MAX_PER_BATCH]
        for index, ok in zip(chunk, _send_batch([mails[index] for index in chunk], purpose), strict=True):
            sent[index] = ok
    if any(sent):
        count_sent_email(sum(sent))
    return sent


def send_with_resend(email: str, code: str) -> bool:
    text, html = _bodies(code)
    return send_email(email, SUBJECT, text, html, "du code de connexion")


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


def count_sent_email(count: int = 1) -> None:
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


def print_to_console(masked_email: str, code: str) -> None:
    # print et non logger : uniquement en local, jamais sur Vercel (delivery_mode le garantit).
    print(f"[connexion] code pour {masked_email} : {code}", flush=True)  # noqa: T201
