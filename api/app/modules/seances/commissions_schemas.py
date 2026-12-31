"""Schémas Pydantic de l'écran Commissions (EB-010)."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.socle.roles_schemas import ReasonIn


class PersonRead(BaseModel):
    user_id: UUID
    first_name: str
    last_name: str


class LeaderRead(PersonRead):
    # Faux : responsable repris de l'Espace Membre, à confirmer pour lui ouvrir l'EB.
    has_role: bool
    # Faux : ne peut pas ouvrir l'EB, par exemple sans adresse @manssuetude.com reliée.
    has_access: bool


class CommissionSummaryRead(BaseModel):
    id: UUID
    name: str
    # Deux au plus.
    leaders: list[LeaderRead]
    vice: PersonRead | None
    member_count: int
    pending_application_count: int
    is_archived: bool


class TeamMemberRead(PersonRead):
    """Une ligne de commission_members : un changement de rôle en ouvre une nouvelle."""

    id: UUID
    role: Literal["leader", "vice", "member"]
    joined_at: datetime
    left_at: datetime | None


class SettingsRead(BaseModel):
    whatsapp_url: str | None
    drive_url: str | None
    google_group_email: str | None


class PermissionsRead(BaseModel):
    """Ce que la personne connectée peut faire ici, pour l'affichage. L'API revérifie à chaque appel."""

    edit: bool
    manage_team: bool
    follow: bool
    actions: bool
    capabilities: bool


class CommissionRead(CommissionSummaryRead):
    description: str | None
    applications_open: bool
    # Vide pour une personne qui ne gère ni les commissions ni celle-ci.
    settings: SettingsRead | None
    archived_at: datetime | None
    archived_by_name: str | None
    archive_reason: str | None
    team: list[TeamMemberRead]
    former_members: list[TeamMemberRead]
    permissions: PermissionsRead
    # Texte proposé pour un refus, à qui peut traiter les candidatures.
    rejection_template: str | None


class ApplicationRead(PersonRead):
    id: UUID
    reason: str
    status: str
    created_at: datetime
    reviewed_at: datetime | None
    reviewed_by_name: str | None
    rejection_reason: str | None


class ActionRead(BaseModel):
    id: UUID
    title: str
    owner_name: str | None
    due_on: date | None
    status: Literal["todo", "in_progress", "in_validation", "done"]


class ObjectiveRead(BaseModel):
    id: UUID
    year: int
    title: str
    status: Literal["open", "reached", "missed", "dropped"]
    review: str | None


Capability = Literal["manage_session_plan", "publish_session_resources", "publish_minutes", "manage_awards"]


class CapabilityRead(BaseModel):
    capability: str
    label: str
    is_active: bool
    granted_at: datetime | None
    granted_by_name: str | None


class CommissionCreateIn(ReasonIn):
    name: str = Field(max_length=100)
    description: str = Field(default="", max_length=5000)
    leader_id: UUID


class CommissionUpdateIn(ReasonIn):
    """Tous les champs des réglages : un lien vide est effacé. La présentation est dans la vitrine (EB-024)."""

    name: str = Field(max_length=100)
    applications_open: bool
    whatsapp_url: str = Field(max_length=500)
    drive_url: str = Field(max_length=500)
    google_group_email: str = Field(max_length=254)


class NewMemberIn(ReasonIn):
    user_id: UUID


class LeaderIn(ReasonIn):
    user_id: UUID


class ViceIn(ReasonIn):
    # Vide : la commission n'a plus de vice-responsable.
    user_id: UUID | None
