"""Mail d'annulation aux personnes inscrites à une séance (EB-025).

Envoyé avant la réponse et non en tâche de fond : sur Vercel, une fonction peut s'arrêter dès la
réponse partie. Un seul appel à Resend suffit pour 100 personnes. Un mail en échec n'annule jamais
l'annulation : la notification reste, et l'écran nomme les personnes à prévenir autrement.
"""

from collections.abc import Callable

from app.core.config import member_url
from app.modules.seances.seances_services import Cancellation, Recipient, member_link
from app.modules.socle.email_service import MailStatus, emails_left_today, record_statuses, send_mails
from app.modules.socle.email_template import SENDER, Button, Mail, Paragraph, Quote, compose, greeting

CancellationMailer = Callable[[Cancellation], None]
MONTHS = (
    "janvier février mars avril mai juin juillet août septembre octobre novembre décembre"  # sans dépendre du système
).split()


def cancellation_mail(cancellation: Cancellation, recipient: Recipient) -> Mail:
    start = cancellation.starts_at
    when = f" du {start.day} {MONTHS[start.month - 1]} {start.year} à {start:%H:%M}" if start else ""
    return compose(
        recipient.email,
        f"Séance annulée : {cancellation.title} - {SENDER}",
        "Séance annulée",
        [
            greeting(recipient.name),
            Paragraph(f"La séance « {cancellation.title} »{when}, à laquelle vous étiez inscrit(e), est annulée."),
            Quote("Raison", cancellation.reason),
            Button("Voir la séance", member_url(member_link(cancellation.session_id))),
        ],
    )


def mail_cancellation(cancellation: Cancellation) -> None:
    """Au-delà du quota du jour, un mail est noté en échec sans être envoyé."""
    recipients = cancellation.recipients
    if not recipients:
        return
    allowed = recipients[: emails_left_today()]
    statuses = send_mails(
        [cancellation_mail(cancellation, recipient) for recipient in allowed], "d'une annulation de séance"
    )
    statuses += [MailStatus.FAILED] * (len(recipients) - len(allowed))
    record_statuses(
        [(recipient.notification_id, status) for recipient, status in zip(recipients, statuses, strict=True)]
    )


def get_cancellation_mailer() -> CancellationMailer:
    """À remplacer dans les tests (dependency_overrides)."""
    return mail_cancellation
