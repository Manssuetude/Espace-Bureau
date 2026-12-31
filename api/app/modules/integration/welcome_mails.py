"""Mails d'accueil d'un nouveau membre (EB-040, EB-041) : textes réglés dans Paramètres > Intégration.

L'EB envoie le mail n°1, à la validation. Le mail n°2, à la confirmation de l'adhésion, est envoyé par l'EM.
"""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.config import member_url
from app.modules.socle.email_template import Block, Button, LinkList, Mail, Paragraph, compose
from app.modules.socle.parametres_kinds import FIRST_NAME, MEMBER_LINK
from app.modules.socle.parametres_registry import MAIL1_DOCUMENTS, MAIL1_OBJET, MAIL1_TEXTE
from app.modules.socle.parametres_services import get_setting


@dataclass(frozen=True)
class WelcomeText:
    subject: str
    body: str
    documents: list[dict[str, str]]


def validation_text(db: Session) -> WelcomeText:
    return WelcomeText(get_setting(db, MAIL1_OBJET), get_setting(db, MAIL1_TEXTE), get_setting(db, MAIL1_DOCUMENTS))


def _fill(template: str, first_name: str) -> str:
    """Le prénom en dernier : son contenu n'est jamais lu comme un champ."""
    return template.replace(MEMBER_LINK, member_url()).replace(FIRST_NAME, first_name)


def welcome_mail(to: str, first_name: str, content: WelcomeText) -> Mail:
    subject = _fill(content.subject, first_name)
    blocks: list[Block] = [Paragraph(_fill(content.body, first_name))]
    if content.documents:
        blocks.append(LinkList("Documents", [(item["title"], item["url"]) for item in content.documents]))
    blocks.append(Button("Accéder à mon Espace Membre", member_url()))
    return compose(to, subject, subject, blocks)
