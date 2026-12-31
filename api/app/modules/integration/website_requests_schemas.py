"""Champs reçus du site et de l'écran pour les demandes du formulaire (EB-044)."""

from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class WebsiteRequestIn(BaseModel):
    """Envoyé par le serveur du site. Un champ inconnu est refusé : rien de plus que prévu n'entre ici."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    submission_id: UUID
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: str = Field(max_length=254)
    phone: str = Field(default="", max_length=40)
    participation_reason: str = Field(default="", max_length=200)
    motivation: str = Field(default="", max_length=5000)
    consent_version: str = Field(min_length=1, max_length=40)
    # Envoi du formulaire, donc accord de la personne.
    submitted_at: AwareDatetime


class SessionChoiceIn(BaseModel):
    session_id: UUID
