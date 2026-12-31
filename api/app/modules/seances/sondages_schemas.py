"""Schémas Pydantic des sondages (EB-032). Des totaux seulement : jamais qui a répondu, ni quoi."""

from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

# `draft` et `scheduled` : anciens sondages de l'Espace Membre. L'EB ouvre toujours tout de suite.
PollState = Literal["draft", "scheduled", "open", "closed"]


class PollSummaryRead(BaseModel):
    id: UUID
    title: str
    state: PollState
    start_date: date
    # Dernier jour pour répondre.
    end_date: date
    session_id: UUID | None
    session_title: str | None
    is_theme_vote: bool
    respondent_count: int
    # Personnes qui peuvent répondre : inscrites à la séance, ou membres actifs.
    invited_count: int


class PollOptionRead(BaseModel):
    id: UUID
    label: str
    votes: int


class PollQuestionRead(BaseModel):
    id: UUID
    question: str
    description: str | None
    single_response: bool
    respondent_count: int
    options: list[PollOptionRead]


class PollPermissionsRead(BaseModel):
    close: bool


class PollRead(PollSummaryRead):
    description: str | None
    live_results: bool
    questions: list[PollQuestionRead]
    permissions: PollPermissionsRead


class PollQuestionIn(BaseModel):
    question: str = Field(max_length=500)
    description: str = Field(default="", max_length=1000)
    single_response: bool = True
    options: list[str] = Field(min_length=2, max_length=20)


class PollIn(BaseModel):
    """Ni « anonyme » ni date de fin : toujours anonyme, une semaine pour répondre."""

    title: str = Field(max_length=255)
    description: str = Field(default="", max_length=2000)
    session_id: UUID | None = None
    # Les membres voient les totaux pendant le vote ; sinon après la clôture.
    live_results: bool = True
    questions: list[PollQuestionIn] = Field(min_length=1, max_length=20)
