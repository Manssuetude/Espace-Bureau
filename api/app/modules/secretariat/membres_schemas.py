"""Schémas Pydantic des écrans Membres (EB-020, EB-021)."""

from datetime import datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class MemberFilter(StrEnum):
    ALL = "tous"
    ACTIVE = "actifs"
    SUSPENDED = "suspendus"
    ADMINS = "administrateurs"
    LEADERS = "responsables"


class MemberOrder(StrEnum):
    ASCENDING = "asc"
    DESCENDING = "desc"


class MemberCommissionRead(BaseModel):
    id: UUID
    name: str
    role: Literal["leader", "vice", "member"]


class MemberRead(BaseModel):
    id: UUID
    first_name: str
    last_name: str
    avatar_url: str | None
    status: Literal["active", "suspended"]
    member_since: datetime | None
    is_admin: bool
    commissions: list[MemberCommissionRead]


class MembersPageRead(BaseModel):
    items: list[MemberRead]
    total: int
    page: int
    page_size: int


class FormerCommissionRead(BaseModel):
    id: UUID
    commission_id: UUID
    name: str
    role: Literal["leader", "vice", "member"]
    joined_at: datetime
    left_at: datetime


class ContactRead(BaseModel):
    """Coordonnées, en lecture seule : seul le membre les modifie, dans l'Espace Membre."""

    email: str
    personal_email: str | None
    phone: str | None
    address: str | None
    postal_code: str | None
    city: str | None


class MemberDetailRead(MemberRead):
    former_commissions: list[FormerCommissionRead]
    # Vide pour qui n'a pas à contacter les membres.
    contact: ContactRead | None
