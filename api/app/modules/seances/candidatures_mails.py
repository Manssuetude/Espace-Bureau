"""Mails de décision sur une candidature (EB-023), aux textes de l'Espace Membre, qui les envoyait."""

from collections.abc import Callable

from app.core.config import member_url
from app.modules.seances.candidatures_services import Decision
from app.modules.socle.email_service import record_statuses, send_mail
from app.modules.socle.email_template import SENDER, Button, Mail, Paragraph, Quote, compose, greeting

DecisionMailer = Callable[[Decision], None]


def decision_mail(decision: Decision) -> Mail:
    name = " ".join(decision.commission_name.split())
    if decision.rejection_reason is None:
        return compose(
            decision.email,
            f"Candidature approuvée - Commission {name} - {SENDER}",
            "Candidature approuvée !",
            [
                greeting(decision.name),
                Paragraph(
                    f"Félicitations ! Votre candidature pour rejoindre la commission « {name} » a été approuvée. "
                    "Vous êtes maintenant membre de cette commission."
                ),
                Button("Voir la commission", member_url(decision.link)),
            ],
        )
    return compose(
        decision.email,
        f"Candidature non retenue - Commission {name} - {SENDER}",
        "Candidature non retenue",
        [
            greeting(decision.name),
            Paragraph(
                "Nous avons le regret de vous informer que votre candidature pour la commission "
                f"« {name} » n'a pas été retenue."
            ),
            Quote("Motif", decision.rejection_reason),
        ],
    )


def mail_decision(decision: Decision) -> None:
    """Après la réponse : un mail en échec n'annule jamais la décision, la notification reste."""
    status = send_mail(decision_mail(decision), "d'une décision de candidature")
    record_statuses([(decision.notification_id, status)])


def get_decision_mailer() -> DecisionMailer:
    """À remplacer dans les tests (dependency_overrides)."""
    return mail_decision
