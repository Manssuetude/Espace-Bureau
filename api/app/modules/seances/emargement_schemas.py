"""Champs des présences d'une séance (EB-029). Ni coordonnée, ni note, ni commentaire."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.socle.roles_schemas import ReasonIn


class PersonRead(BaseModel):
    user_id: UUID
    first_name: str
    last_name: str
    is_guest: bool


class AttendeeRead(PersonRead):
    source: Literal["app", "on_site"] | None
    # Vides : pas encore présente.
    method: Literal["qr", "manual", "on_site"] | None
    recorded_at: datetime | None
    recorded_by_name: str | None


class AttendanceRead(BaseModel):
    # Séance non annulée, à partir de son jour, pour qui peut modifier.
    can_record: bool
    people: list[AttendeeRead]


class PeopleFoundRead(BaseModel):
    items: list[PersonRead]


class AttendanceIn(ReasonIn):
    user_ids: list[UUID] = Field(min_length=1, max_length=200)


class OnSiteIn(ReasonIn):
    user_id: UUID


class RemovalIn(ReasonIn):
    user_id: UUID
