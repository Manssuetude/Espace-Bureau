"""Schémas Pydantic des salles (EB-030)."""

from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.socle.roles_schemas import ReasonIn


class LocationRead(BaseModel):
    id: UUID
    # Vide pour une ancienne salle connue par sa seule adresse.
    name: str | None
    address: str
    instructions: str | None
    # Archivée : plus proposée pour une nouvelle séance, toujours affichée sur les anciennes.
    is_archived: bool
    # Séances annulées comprises. Une salle ne se supprime que si les deux comptes sont à zéro.
    session_count: int
    event_count: int


class LocationIn(BaseModel):
    name: str = Field(max_length=255)
    address: str = Field(max_length=500)
    instructions: str = Field(default="", max_length=2000)


class LocationUpdateIn(LocationIn, ReasonIn):
    pass


class LocationArchiveIn(ReasonIn):
    archived: bool
