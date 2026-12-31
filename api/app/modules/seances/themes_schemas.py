"""Schémas Pydantic des thèmes (EB-031) : propositions, tri et vote."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.seances.sondages_schemas import PollState

# `current` : ancien état de l'Espace Membre, que l'EB n'écrit jamais.
ThemeStatus = Literal["pending", "approved", "rejected", "current"]


class ThemeRead(BaseModel):
    id: UUID
    title: str
    description: str
    category: str | None
    status: ThemeStatus
    submitted_by_name: str | None
    submitted_at: datetime | None
    reviewed_by_name: str | None
    reviewed_at: datetime | None
    # Raison pour laquelle le thème a été écarté.
    review_notes: str | None
    # Séances non annulées qui portent ce thème.
    session_count: int


class ProposalWindowRead(BaseModel):
    id: UUID
    is_open: bool
    starts_at: datetime
    # Dernier instant prévu pour proposer. Une fermeture anticipée ne le change pas.
    ends_at: datetime
    proposal_count: int


class ThemeVoteOptionRead(BaseModel):
    theme_id: UUID
    title: str
    votes: int


class ThemeVoteRead(BaseModel):
    poll_id: UUID
    state: PollState
    # Dernier jour pour voter.
    end_date: date
    respondent_count: int
    invited_count: int
    options: list[ThemeVoteOptionRead]
    # Vide pendant le vote et si personne n'a voté. Plusieurs : égalité, le Bureau choisit.
    winner_ids: list[UUID]


class ThemePeriodRead(BaseModel):
    """Dernière période de propositions et dernier vote. Vides avant les premiers."""

    window: ProposalWindowRead | None
    vote: ThemeVoteRead | None


class OpenWindowIn(BaseModel):
    # Dernier jour pour proposer, inclus, à l'heure de Paris.
    ends_on: date


class ThemeDecisionIn(BaseModel):
    decision: Literal["approved", "rejected"]
    # Obligatoire pour écarter.
    reason: str = Field(default="", max_length=500)


class ThemeVoteIn(BaseModel):
    theme_ids: list[UUID] = Field(min_length=2, max_length=20)
