"""Mail d'annulation aux personnes inscrites à une séance (EB-025).

Envoyé avant la réponse et non en tâche de fond : sur Vercel, une fonction peut s'arrêter dès la
réponse partie. Un seul appel à Resend suffit pour 100 personnes. Un mail en échec n'annule jamais
l'annulation : la notification reste, et l'écran nomme les personnes à prévenir autrement.
"""

import logging
from collections.abc import Callable
from html import escape

from app.core.config import get_settings
from app.modules.seances.candidatures_mails import EM_PRODUCTION_URL, SENDER
from app.modules.seances.seances_services import Cancellation, Recipient, member_link
from app.modules.socle.email_service import Mail, deliver_batch, emails_left_today

logger = logging.getLogger(__name__)

CancellationMailer = Callable[[Cancellation], None]
MONTHS = (
    "janvier février mars avril mai juin juillet août septembre octobre novembre décembre"  # sans dépendre du système
).split()


def cancellation_mail(cancellation: Cancellation, recipient: Recipient) -> Mail:
    """Le titre, le nom et la raison sont saisis par des personnes : échappés dans le HTML."""
    link = f"{(get_settings().em_base_url or EM_PRODUCTION_URL).rstrip('/')}{member_link(cancellation.session_id)}"
    start = cancellation.starts_at
    when = f" du {start.day} {MONTHS[start.month - 1]} {start.year} à {start:%H:%M}" if start else ""
    greeting = f"Bonjour {recipient.name}," if recipient.name else "Bonjour,"
    message = f"La séance « {cancellation.title} »{when}, à laquelle vous étiez inscrit(e), est annulée."
    text = f"{greeting}\n\n{message}\n\nRaison : {cancellation.reason}\n\nVoir la séance : {link}\n"
    html = (
        f"<h1>Séance annulée</h1><p>{escape(greeting)}</p><p>{escape(message)}</p>"
        f'<p><strong>Raison :</strong></p><p style="white-space:pre-line">{escape(cancellation.reason)}</p>'
        f'<p><a href="{escape(link)}">Voir la séance</a></p>'
    )
    return Mail(recipient.email, f"Séance annulée : {cancellation.title} - {SENDER}", text, html)


def _record(statuses: dict[str, list[Recipient]]) -> None:
    from app.core import database
    from app.modules.socle.notifications_repositories import NotificationRepository

    if database.engine is None:
        return
    try:
        with database.engine.begin() as connection:
            notifications = NotificationRepository(connection)
            for status, recipients in statuses.items():
                for recipient in recipients:
                    notifications.set_email_status(recipient.notification_id, status)
    except Exception:  # noqa: BLE001 : la séance est déjà annulée
        logger.warning("Statut des mails d'annulation non enregistré.")


def mail_cancellation(cancellation: Cancellation) -> None:
    recipients = cancellation.recipients
    if not recipients:
        return
    allowed = recipients[: emails_left_today()]
    sent = deliver_batch(
        [cancellation_mail(cancellation, recipient) for recipient in allowed], "d'une annulation de séance"
    )
    delivered = [recipient for recipient, ok in zip(allowed, sent, strict=True) if ok]
    _record({"sent": delivered, "failed": [recipient for recipient in recipients if recipient not in delivered]})


def get_cancellation_mailer() -> CancellationMailer:
    """À remplacer dans les tests (dependency_overrides)."""
    return mail_cancellation
