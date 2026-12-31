"""Aperçu d'un mail d'accueil en cours de saisie (EB-041). Rien n'est enregistré ni envoyé."""

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.security import require_right
from app.modules.integration.services import INVITATIONS
from app.modules.integration.welcome_mails import WelcomeText, welcome_mail
from app.modules.socle.email_template import LOGO, LOGO_ID
from app.modules.socle.parametres_kinds import InvalidValueError
from app.modules.socle.parametres_registry import MAIL1_DOCUMENTS, MAIL1_OBJET, MAIL1_TEXTE, Setting
from app.modules.socle.roles_services import invalid

router = APIRouter(prefix="/mails-accueil", tags=["integration"])

EXAMPLE_FIRST_NAME = "Camille"


class PreviewIn(BaseModel):
    subject: str
    body: str
    documents: list[dict[str, str]] = Field(max_length=100)


class PreviewRead(BaseModel):
    subject: str
    html: str


def _checked(setting: Setting, label: str, value: Any) -> Any:
    try:
        return setting.kind.check(value)
    except InvalidValueError as exc:
        raise invalid(f"{label} : {exc}") from exc


@router.post("/apercu", response_model=PreviewRead, dependencies=[Depends(require_right(*INVITATIONS, "write"))])
def preview_welcome_mail(body: PreviewIn) -> PreviewRead:
    """Vaut pour les deux mails : mêmes champs, mêmes limites et même modèle."""
    content = WelcomeText(
        _checked(MAIL1_OBJET, "Objet", body.subject),
        _checked(MAIL1_TEXTE, "Texte", body.body),
        _checked(MAIL1_DOCUMENTS, "Documents", body.documents),
    )
    mail = welcome_mail("", EXAMPLE_FIRST_NAME, content)
    # Le logo est une pièce jointe du mail : l'aperçu, lui, n'a pas de pièce jointe.
    return PreviewRead(subject=mail.subject, html=mail.html.replace(f"cid:{LOGO_ID}", f"data:image/png;base64,{LOGO}"))
