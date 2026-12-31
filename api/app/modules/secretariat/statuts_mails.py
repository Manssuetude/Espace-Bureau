"""Mails de suspension et de réactivation (EB-022) : un seul destinataire, envoyés tout de suite.

La raison n'y est jamais reprise : elle reste dans l'EB.
"""

from collections.abc import Callable

from app.core.config import member_url
from app.modules.secretariat.statuts_services import StatusChange
from app.modules.socle.email_service import send_mail
from app.modules.socle.email_template import SENDER, Button, Mail, Paragraph, compose, greeting

StatusMailer = Callable[[StatusChange], None]


def status_mail(change: StatusChange) -> Mail:
    if change.suspended:
        return compose(
            change.email,
            f"Votre compte est suspendu - {SENDER}",
            "Votre compte est suspendu",
            [
                greeting(change.name),
                Paragraph(
                    "Votre compte membre a été suspendu par le Bureau. Vous ne pouvez plus vous connecter à "
                    "l'Espace Membre et vous ne faites plus partie de vos commissions."
                ),
                Paragraph("Pour toute question, adressez-vous au Bureau de l'association."),
            ],
        )
    return compose(
        change.email,
        f"Votre compte est réactivé - {SENDER}",
        "Votre compte est réactivé",
        [
            greeting(change.name),
            Paragraph(
                "Votre compte membre est de nouveau actif : vous pouvez vous connecter à l'Espace Membre avec la "
                "même adresse. Pour rejoindre une commission, candidatez de nouveau."
            ),
            Button("Accéder à la plateforme", member_url()),
        ],
    )


def mail_status(change: StatusChange) -> None:
    """Après la réponse : un mail en échec n'annule jamais le changement de statut."""
    purpose = "d'une suspension" if change.suspended else "d'une réactivation"
    send_mail(status_mail(change), purpose)


def get_status_mailer() -> StatusMailer:
    """À remplacer dans les tests (dependency_overrides)."""
    return mail_status
