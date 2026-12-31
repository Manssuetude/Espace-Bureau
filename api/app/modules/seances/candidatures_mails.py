"""Mails de décision sur une candidature (EB-023), aux textes de l'Espace Membre, qui les envoyait."""

import logging
from collections.abc import Callable
from html import escape
from uuid import UUID

from app.core.config import get_settings
from app.modules.seances.candidatures_services import Decision
from app.modules.socle.email_service import count_sent_email, deliver_email

logger = logging.getLogger(__name__)

SENDER = "Manssuétude"
EM_PRODUCTION_URL = "https://membres.manssuetude.com"
DecisionMailer = Callable[[Decision], None]


def decision_mail(decision: Decision) -> tuple[str, str, str]:
    """Sujet, texte et HTML. Le nom, la commission et la raison sont saisis par des personnes : échappés."""
    name = " ".join(decision.commission_name.split())
    link = f"{(get_settings().em_base_url or EM_PRODUCTION_URL).rstrip('/')}{decision.link}"
    if decision.rejection_reason is None:
        subject = f"Candidature approuvée - Commission {name} - {SENDER}"
        title = "Candidature approuvée !"
        message = (
            f"Félicitations ! Votre candidature pour rejoindre la commission « {name} » a été approuvée. "
            "Vous êtes maintenant membre de cette commission."
        )
        text_end = f"Voir la commission : {link}"
        html_end = f'<p><a href="{escape(link)}">Voir la commission</a></p>'
    else:
        subject = f"Candidature non retenue - Commission {name} - {SENDER}"
        title = "Candidature non retenue"
        message = (
            "Nous avons le regret de vous informer que votre candidature pour la commission "
            f"« {name} » n'a pas été retenue."
        )
        text_end = f"Motif : {decision.rejection_reason}"
        html_end = (
            f'<p><strong>Motif :</strong></p><p style="white-space:pre-line">{escape(decision.rejection_reason)}</p>'
        )
    greeting = f"Bonjour {decision.name}," if decision.name else "Bonjour,"
    text = f"{greeting}\n\n{message}\n\n{text_end}\n"
    html = f"<h1>{title}</h1><p>{escape(greeting)}</p><p>{escape(message)}</p>{html_end}"
    return subject, text, html


def _record_status(notification_id: UUID, status: str) -> None:
    from app.core import database
    from app.modules.socle.notifications_repositories import NotificationRepository

    if database.engine is None:
        return
    try:
        with database.engine.begin() as connection:
            NotificationRepository(connection).set_email_status(notification_id, status)
    except Exception:  # noqa: BLE001 : la décision est déjà enregistrée
        logger.warning("Statut d'un mail de candidature non enregistré.")


def mail_decision(decision: Decision) -> None:
    """Après la réponse : un mail en échec n'annule jamais la décision, la notification reste."""
    subject, text, html = decision_mail(decision)
    sent = deliver_email(decision.email, subject, text, html, "d'une décision de candidature")
    if sent:
        count_sent_email()
    _record_status(decision.notification_id, "sent" if sent else "failed")


def get_decision_mailer() -> DecisionMailer:
    """À remplacer dans les tests (dependency_overrides)."""
    return mail_decision
