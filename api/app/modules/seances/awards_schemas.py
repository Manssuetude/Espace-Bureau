"""Schémas Pydantic des Awards (EB-036)."""

from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from app.modules.seances.awards_phases import CategoryStatus, EditionPhase
from app.modules.socle.roles_schemas import ReasonIn

TargetType = Literal["member", "commission"]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
Icon = Annotated[str, StringConstraints(strip_whitespace=True, max_length=10)]


class CategoryRead(BaseModel):
    id: UUID
    edition_year: int
    name: str
    description: str
    icon: str
    target_type: TargetType
    status: CategoryStatus
    reveal_at: datetime | None
    nomination_count: int
    nominator_count: int
    finalist_count: int
    voter_count: int


class AwardSessionRead(BaseModel):
    id: UUID
    title: str
    date: date


class AwardsRead(BaseModel):
    edition_year: int
    # Édition passée : lecture seule, sans calendrier.
    is_current: bool
    # Toutes les éditions, la plus récente d'abord.
    editions: list[int]
    phase: EditionPhase
    teasing_start_at: datetime | None
    nomination_start_at: datetime | None
    nomination_end_at: datetime | None
    vote_start_at: datetime | None
    vote_end_at: datetime | None
    ceremony_session_id: UUID | None
    # Séances proposées pour la cérémonie : à venir, et celle déjà choisie.
    sessions: list[AwardSessionRead]
    nominator_count: int
    voter_count: int
    active_member_count: int
    categories: list[CategoryRead]
    can_manage: bool


class NomineeRead(BaseModel):
    user_id: UUID
    name: str
    count: int
    is_finalist: bool


class FinalistRead(BaseModel):
    id: UUID
    name: str
    # Vide tant que le vote n'est pas clos.
    votes: int | None
    is_winner: bool


class CategoryDetailRead(CategoryRead):
    # Sans le nom de ceux qui ont proposé.
    nominees: list[NomineeRead]
    finalists: list[FinalistRead]
    can_manage: bool


class CeremonyFinalistRead(BaseModel):
    id: UUID
    name: str
    votes: int


class CeremonyCategoryRead(BaseModel):
    id: UUID
    name: str
    description: str
    icon: str
    finalists: list[CeremonyFinalistRead]
    # Premiers à égalité, vide sinon.
    tied_ids: list[UUID]
    # Vide : égalité à trancher.
    winner_ids: list[UUID]


class CalendarIn(ReasonIn):
    """Édition en cours. Dates sans fuseau : heure de Paris. Une date vide efface l'étape."""

    teasing_start_at: datetime | None
    nomination_start_at: datetime | None
    nomination_end_at: datetime | None
    vote_start_at: datetime | None
    vote_end_at: datetime | None
    ceremony_session_id: UUID | None


class EditionIn(ReasonIn):
    edition_year: int = Field(ge=2020, le=2100)
    # Prix de l'édition en cours à recréer dans la nouvelle.
    category_ids: list[UUID] = Field(default=[], max_length=100)


class CategoryIn(BaseModel):
    name: Name
    description: Description = ""
    icon: Icon = ""
    target_type: TargetType


class CategoryUpdateIn(ReasonIn):
    """Le type ne change pas : les finalistes en dépendent."""

    name: Name
    description: Description
    icon: Icon


class FinalistsIn(ReasonIn):
    user_ids: list[UUID] = Field(min_length=1, max_length=50)


class CeremonyIn(ReasonIn):
    # Tous les prix en attente, dans l'ordre de passage.
    order: list[UUID] = Field(min_length=1, max_length=100)
    # Égalités tranchées : finalistes retenus, par prix.
    choices: dict[UUID, list[UUID]] = Field(default_factory=dict)
