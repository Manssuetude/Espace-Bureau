"""Mail à un invité devenu membre (EB-035), au texte de l'Espace Membre, qui l'envoyait. Le vrai mail d'accueil
viendra avec EB-040. Un seul destinataire : ce n'est pas un mail de masse."""

from collections.abc import Callable
from html import escape

from app.core.config import get_settings
from app.modules.integration.services import Welcome
from app.modules.seances.candidatures_mails import EM_PRODUCTION_URL, SENDER, record_status
from app.modules.socle.email_service import count_sent_email, deliver_email

WelcomeMailer = Callable[[Welcome], None]


def welcome_mail(welcome: Welcome) -> tuple[str, str, str]:
    """Sujet, texte et HTML. Le nom est saisi par la personne : échappé."""
    link = (get_settings().em_base_url or EM_PRODUCTION_URL).rstrip("/")
    greeting = f"Bonjour {welcome.name}," if welcome.name else "Bonjour,"
    message = (
        "Votre compte invité a été promu en compte membre. Bienvenue officiellement dans la communauté ! "
        "Connectez-vous avec la même adresse."
    )
    text = f"{greeting}\n\n{message}\n\nAccéder à la plateforme : {link}\n"
    html = (
        f"<h1>Félicitations, vous êtes membre !</h1><p>{escape(greeting)}</p><p>{escape(message)}</p>"
        f'<p><a href="{escape(link)}">Accéder à la plateforme</a></p>'
    )
    return f"Félicitations ! Vous êtes maintenant membre - {SENDER}", text, html


def mail_welcome(welcome: Welcome) -> None:
    """Après la réponse : un mail en échec n'annule jamais la validation, la notification reste."""
    subject, text, html = welcome_mail(welcome)
    sent = deliver_email(welcome.email, subject, text, html, "de bienvenue d'un membre")
    if sent:
        count_sent_email()
    record_status(welcome.notification_id, "sent" if sent else "failed")


def get_welcome_mailer() -> WelcomeMailer:
    """À remplacer dans les tests (dependency_overrides)."""
    return mail_welcome
