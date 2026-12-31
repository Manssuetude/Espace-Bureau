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


class LocationIn(BaseModel):
    name: str = Field(max_length=255)
    address: str = Field(max_length=500)
    instructions: str = Field(default="", max_length=2000)


class LocationUpdateIn(LocationIn, ReasonIn):
    pass
