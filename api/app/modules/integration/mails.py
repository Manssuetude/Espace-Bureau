"""Mail à un invité devenu membre (EB-035), au texte de l'Espace Membre, qui l'envoyait. Le vrai mail d'accueil
viendra avec EB-040. Un seul destinataire : ce n'est pas un mail de masse."""

from collections.abc import Callable

from app.core.config import member_url
from app.modules.integration.services import Welcome
from app.modules.socle.email_service import record_statuses, send_mail
from app.modules.socle.email_template import SENDER, Button, Mail, Paragraph, compose, greeting

WelcomeMailer = Callable[[Welcome], None]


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
