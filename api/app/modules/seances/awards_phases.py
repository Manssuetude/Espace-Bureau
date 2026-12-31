"""Phases des Awards (EB-036). Fonctions pures, mêmes règles que l'Espace Membre (award_service._compute_status et
_compute_edition_phase) : les membres et le Bureau doivent voir la même phase."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

EditionPhase = Literal["not_started", "teasing", "nomination", "selection", "vote", "ceremony_pending", "published"]
CategoryStatus = Literal[
    "nomination", "curation", "vote_scheduled", "vote_open", "awaiting_ceremony", "results_published", "not_awarded"
]


@dataclass(frozen=True)
class Calendar:
    teasing_start_at: datetime | None = None
    nomination_start_at: datetime | None = None
    nomination_end_at: datetime | None = None
    vote_start_at: datetime | None = None
    vote_end_at: datetime | None = None


@dataclass(frozen=True)
class Finalist:
    id: UUID
    votes: int
    is_winner: bool


def edition_phase(calendar: Calendar, has_published: bool, now: datetime) -> EditionPhase:
    """Une date vide arrête l'édition à la phase d'avant."""
    if calendar.teasing_start_at is None and calendar.nomination_start_at is None:
        return "not_started"
    if calendar.teasing_start_at and now < calendar.teasing_start_at:
        return "not_started"
    steps: list[tuple[datetime | None, EditionPhase]] = [
        (calendar.nomination_start_at, "teasing"),
        (calendar.nomination_end_at, "nomination"),
        (calendar.vote_start_at, "selection"),
        (calendar.vote_end_at, "vote"),
    ]
    for end, phase in steps:
        if end is None or now < end:
            return phase
    return "published" if has_published else "ceremony_pending"


def category_status(
    calendar: Calendar, nominations_open: bool, has_finalists: bool, is_published: bool, now: datetime
) -> CategoryStatus:
    if nominations_open and (calendar.nomination_end_at is None or now < calendar.nomination_end_at):
        return "nomination"
    if not has_finalists:
        return "curation"
    if is_published:
        return "results_published"
    if calendar.vote_end_at and now >= calendar.vote_end_at:
        return "awaiting_ceremony"
    if calendar.vote_start_at is None or now < calendar.vote_start_at:
        return "vote_scheduled"
    return "vote_open"


def past_status(is_published: bool) -> CategoryStatus:
    """Édition passée : son calendrier n'existe plus, seul compte le résultat."""
    return "results_published" if is_published else "not_awarded"


def tied_ids(finalists: Sequence[Finalist]) -> list[UUID]:
    """Les premiers à égalité. Vide s'il y a un seul premier."""
    best = max((item.votes for item in finalists), default=0)
    first = [item.id for item in finalists if item.votes == best]
    return first if len(first) > 1 else []


def is_valid_choice(tied: Sequence[UUID], chosen: Sequence[UUID]) -> bool:
    """Égalité : un seul des premiers, ou tous ensemble (co-lauréats)."""
    return set(chosen) <= set(tied) and len(set(chosen)) == len(chosen) and len(chosen) in (1, len(tied))


def winner_ids(finalists: Sequence[Finalist]) -> list[UUID]:
    """Lauréats d'un vote clos. Vide : égalité pas encore tranchée."""
    tied = tied_ids(finalists)
    if tied:
        chosen = [item.id for item in finalists if item.is_winner]
        return chosen if is_valid_choice(tied, chosen) else []
    return [item.id for item in sorted(finalists, key=lambda item: item.votes, reverse=True)[:1]]
