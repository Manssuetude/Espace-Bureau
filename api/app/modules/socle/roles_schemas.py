"""Schémas Pydantic des rôles et des droits (EB-009).

La raison est facultative ici et exigée par le service : une raison vide donne
`422 motif_obligatoire`, un code que l'écran sait afficher.
"""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

Level = Literal["none", "read", "write"]


class ReasonIn(BaseModel):
    reason: str = Field(default="", max_length=500)


# -- Lecture ------------------------------------------------------------------------------------


class CatalogPartRead(BaseModel):
    module: str
    part: str
    label: str
    kind: Literal["part", "special"]
    commission_scope: bool
    admin_only: bool


class CommissionRead(BaseModel):
    id: UUID
    name: str


class CatalogRead(BaseModel):
    parts: list[CatalogPartRead]
    commissions: list[CommissionRead]


class RoleSummaryRead(BaseModel):
    id: UUID
    code: str
    name: str
    description: str | None
    public_title: str | None
    is_admin: bool
    scope: Literal["global", "commission"]
    archived_at: datetime | None
    archive_reason: str | None
    holder_count: int


class RoleRightRead(BaseModel):
    module: str
    part: str
    level: Level


class RoleHolderRead(BaseModel):
    assignment_id: UUID
    user_id: UUID
    first_name: str
    last_name: str
    commission_name: str | None
    starts_on: date
    ends_on: date | None


class RoleRead(RoleSummaryRead):
    rights: list[RoleRightRead]
    holders: list[RoleHolderRead]


class PersonSummaryRead(BaseModel):
    """Jamais l'adresse personnelle : seulement l'adresse Manssuétude reliée."""

    user_id: UUID
    first_name: str
    last_name: str
    workspace_email: str | None
    is_admin: bool
    has_access: bool
    refusal: str | None
    roles: list[str]
    one_off_count: int


class LeaderMismatchRead(BaseModel):
    problem: Literal["attribution_sans_leader", "leader_sans_attribution"]
    commission_name: str
    user_id: UUID
    first_name: str
    last_name: str


class PeopleRead(BaseModel):
    items: list[PersonSummaryRead]
    mismatches: list[LeaderMismatchRead]


class AssignmentRead(BaseModel):
    id: UUID
    role_id: UUID
    role_name: str
    role_is_admin: bool
    commission_name: str | None
    starts_on: date
    ends_on: date | None
    reason: str | None
    assigned_by_name: str
    created_at: datetime
    ended_at: datetime | None
    ended_by_name: str | None
    end_reason: str | None
    state: Literal["a_venir", "en_cours", "termine"]


class OneOffRightRead(BaseModel):
    id: UUID
    module: str
    part: str
    label: str
    level: Literal["read", "write"]
    commission_name: str | None
    reason: str
    granted_by_name: str
    starts_at: datetime
    expires_at: datetime | None
    revoked_at: datetime | None
    revoked_by_name: str | None
    revoke_reason: str | None
    state: Literal["en_cours", "termine"]


class EffectiveRightRead(BaseModel):
    module: str
    part: str
    level: Level
    commission_name: str | None


class PersonRead(BaseModel):
    user_id: UUID
    first_name: str
    last_name: str
    is_active_member: bool
    workspace_email: str | None
    is_admin: bool
    has_access: bool
    refusal: str | None
    assignments: list[AssignmentRead]
    one_off_rights: list[OneOffRightRead]
    effective_rights: list[EffectiveRightRead]
    led_commissions: list[CommissionRead]


# -- Écriture -----------------------------------------------------------------------------------


class RoleIn(ReasonIn):
    name: str = Field(max_length=80)
    description: str | None = Field(default=None, max_length=500)
    public_title: str | None = Field(default=None, max_length=80)


class RoleRightsIn(ReasonIn):
    """Seulement les cases modifiées : deux admins qui changent des parties différentes ne
    s'écrasent pas."""

    rights: list[RoleRightRead] = Field(min_length=1, max_length=200)


class AccountIn(ReasonIn):
    workspace_email: str = Field(max_length=254)


class AssignmentIn(ReasonIn):
    user_id: UUID
    role_id: UUID
    commission_id: UUID | None = None
    starts_on: date | None = None
    ends_on: date | None = None


class OneOffRightIn(ReasonIn):
    user_id: UUID
    module: str = Field(max_length=50)
    part: str = Field(max_length=50)
    level: Literal["read", "write"]
    commission_id: UUID | None = None
    expires_on: date | None = None


class CreatedRead(BaseModel):
    id: UUID
