"""Mails de l'Intégration, aux textes de l'Espace Membre, qui les envoyait. Un seul destinataire à la fois.

- Invité devenu membre (EB-035). Le vrai mail d'accueil viendra avec EB-040.
- Invitation à une séance (EB-037).
- Réponse au membre qui a demandé une invitation (EB-112).
"""

from collections.abc import Callable

from app.core.config import member_url
from app.modules.integration.invitations_repositories import InvitationRow
from app.modules.integration.requests_services import RequestAnswer
from app.modules.integration.services import Welcome
from app.modules.seances.seances_mails import MONTHS
from app.modules.socle.email_service import MailStatus, record_statuses, send_mail
from app.modules.socle.email_template import SENDER, Button, Mail, Paragraph, Quote, compose, greeting

WelcomeMailer = Callable[[Welcome], None]
InvitationMailer = Callable[[InvitationRow], MailStatus]
AnswerMailer = Callable[[RequestAnswer], None]


def welcome_mail(welcome: Welcome) -> Mail:
    return compose(
        welcome.email,
        f"Félicitations ! Vous êtes maintenant membre - {SENDER}",
        "Félicitations, vous êtes membre !",
        [
            greeting(welcome.name),
            Paragraph(
                "Votre compte invité a été promu en compte membre. Bienvenue officiellement dans la communauté ! "
                "Connectez-vous avec la même adresse."
            ),
            Button("Accéder à la plateforme", member_url()),
        ],
    )


def mail_welcome(welcome: Welcome) -> None:
    """Après la réponse : un mail en échec n'annule jamais la validation, la notification reste."""
    record_statuses([(welcome.notification_id, send_mail(welcome_mail(welcome), "de bienvenue d'un membre"))])


def get_welcome_mailer() -> WelcomeMailer:
    """À remplacer dans les tests (dependency_overrides)."""
    return mail_welcome


def invitation_mail(invitation: InvitationRow) -> Mail:
    day, start = invitation.session_date, invitation.start_time
    when = f" du {day.day} {MONTHS[day.month - 1]} {day.year}" if day else ""
    when += f" à {start:%H:%M}" if day and start else ""
    return compose(
        invitation.email,
        f"Invitation à une séance - {SENDER}",
        "Invitation à une séance",
        [
            greeting(None),
            Paragraph(f"Vous êtes invité(e) à la séance « {invitation.session_title} »{when}."),
            Button("Accepter l'invitation", member_url(f"/invitation/{invitation.code}")),
            Paragraph("Ce lien est personnel et reste valable 7 jours."),
        ],
    )


def mail_invitation(invitation: InvitationRow) -> MailStatus:
    return send_mail(invitation_mail(invitation), "d'une invitation à une séance")


def get_invitation_mailer() -> InvitationMailer:
    """À remplacer dans les tests (dependency_overrides)."""
    return mail_invitation


def answer_mail(answer: RequestAnswer) -> Mail:
    about = f"Votre demande d'inviter {answer.guest_name} à la séance « {answer.session_title} »"
    if answer.refusal_reason is None:
        return compose(
            answer.email,
            f"Votre demande d'invitation a été acceptée - {SENDER}",
            "Demande d'invitation acceptée",
            [
                greeting(answer.name),
                Paragraph(f"{about} a été acceptée. L'invitation a été envoyée à la personne concernée."),
            ],
        )
    return compose(
        answer.email,
        f"Votre demande d'invitation n'a pas été retenue - {SENDER}",
        "Demande d'invitation non retenue",
        [
            greeting(answer.name),
            Paragraph(f"{about} n'a pas été retenue."),
            Quote("Motif", answer.refusal_reason),
        ],
    )


def mail_answer(answer: RequestAnswer) -> None:
    """Après la réponse : un mail en échec n'annule jamais la décision, la notification reste."""
    record_statuses([(answer.notification_id, send_mail(answer_mail(answer), "de réponse à une demande"))])


def get_answer_mailer() -> AnswerMailer:
    """À remplacer dans les tests (dependency_overrides)."""
    return mail_answer
