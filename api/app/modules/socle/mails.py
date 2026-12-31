"""Mails du socle : code de connexion (EB-006), alerte des tâches planifiées (COM-015), essai (EB-018)."""

from app.modules.socle.email_template import Code, Mail, Paragraph, compose

LOGIN_SUBJECT = "Ton code de connexion à l'Espace Bureau"


def login_code_mail(email: str, code: str) -> Mail:
    return compose(
        email,
        LOGIN_SUBJECT,
        "Connexion à l'Espace Bureau",
        [
            Paragraph("Voici ton code de connexion :"),
            Code(code),
            Paragraph("Il est valable 10 minutes et ne sert qu'une fois. Si tu n'as rien demandé, ignore ce message."),
        ],
    )


def alert_mail(to: str, subject: str, text: str) -> Mail:
    return compose(to, subject, "Tâches planifiées en échec", [Paragraph(part) for part in text.split("\n\n")])


def trial_mail(to: str) -> Mail:
    return compose(
        to,
        "Mail de test de l'Espace Bureau",
        "Mail de test",
        [
            Paragraph("Si tu lis ce message, l'Espace Bureau sait envoyer des mails."),
            Paragraph("Vérifie le logo, l'orange des titres et le gris du texte."),
        ],
    )
