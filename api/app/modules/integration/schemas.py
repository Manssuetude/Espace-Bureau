"""Champs des invités (EB-035)."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class GuestSummaryRead(BaseModel):
    id: UUID
    first_name: str
    last_name: str
    # Refusé : la personne reste invitée, une nouvelle décision est possible.
    state: Literal["pending", "refused"]
    received: int
    invitation_limit: int
    remaining: int
    attended_count: int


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
    invitations: list[InvitationRead]
    decisions: list[DecisionRead]
    exceptions: list[ExceptionRead]
    permissions: GuestPermissionsRead
