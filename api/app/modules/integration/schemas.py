"""Champs des invités (EB-035, EB-038, EB-113)."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class GuestSummaryRead(BaseModel):
    id: UUID
    first_name: str
    last_name: str
    # En attente : pas encore venue. À décider : venue au moins une fois. Refusée : elle reste invitée,
    # et peut encore être validée.
    state: Literal["waiting", "to_decide", "refused"]
    # Dernière séance où la personne est inscrite.
    session_title: str | None
    session_date: date | None
    received: int
    invitation_limit: int
    remaining: int
    attended_count: int


class AcceptedGuestRead(BaseModel):
    """Invité devenu membre : sa fiche est celle du module Secrétariat."""

    id: UUID
    first_name: str
    last_name: str
    decided_at: datetime
    decided_by_name: str | None


class GuestSearchItemRead(BaseModel):
    """De quoi reconnaître un invité. Jamais son adresse mail ni son téléphone."""

    id: UUID
    first_name: str
    last_name: str
    session_title: str | None


class GuestSearchRead(BaseModel):
    items: list[GuestSearchItemRead]


class InvitationRead(BaseModel):
    session_title: str
    session_date: date | None
    # `cancelled` : ne compte pas dans la limite.
    status: Literal["pending", "used", "expired", "cancelled"]
    created_at: datetime | None


class DecisionRead(BaseModel):
    decision: Literal["accepted", "refused"]
    reason: str | None
    decided_by_name: str | None
    decided_at: datetime


class ExceptionRead(BaseModel):
    reason: str
    granted_by_name: str | None
    created_at: datetime


class GuestPermissionsRead(BaseModel):
    decide: bool
    lift_limit: bool


class GuestRead(GuestSummaryRead):
    email: str
    phone: str | None
    invitations: list[InvitationRead]
    decisions: list[DecisionRead]
    exceptions: list[ExceptionRead]
    permissions: GuestPermissionsRead


class NewMemberRead(BaseModel):
    """Étapes d'arrivée d'un membre (EB-042). Dit quels champs du profil manquent, jamais leur contenu."""

    id: UUID
    first_name: str
    last_name: str
    member_since: date
    first_login: bool
    profile: bool
    missing_fields: list[Literal["telephone", "date_naissance", "contact_urgence", "photo", "bio"]]
    first_session: bool
    commission: bool
    last_progress_on: date
    is_stalled: bool


class NewMembersRead(BaseModel):
    months: int
    alert_days: int
    items: list[NewMemberRead]
