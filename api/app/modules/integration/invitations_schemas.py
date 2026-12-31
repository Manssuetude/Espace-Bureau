"""Champs des invitations à une séance (EB-037)."""

from datetime import date, datetime, time
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class InvitationIn(BaseModel):
    email: str = Field(max_length=254)
    session_id: UUID


class SentInvitationRead(BaseModel):
    id: UUID
    # `none` : adresse non autorisée hors production. Dans les deux derniers cas, l'invitation existe.
    email_status: Literal["sent", "none", "failed"]
    remaining: int


class UnansweredInvitationRead(BaseModel):
    id: UUID
    email: str
    session_id: UUID
    session_title: str
    session_date: date | None
    expires_at: datetime
    is_expired: bool
    created_at: datetime | None
    created_by_name: str | None


class OpenSessionRead(BaseModel):
    id: UUID
    title: str
    date: date | None
    start_time: time | None
    registered_count: int
    max_participants: int | None
