"""Schémas Pydantic des avis (EB-033). Ni nom, ni date, ni identifiant de l'inscription."""

import datetime as dt
from uuid import UUID

from pydantic import BaseModel


class RatedSessionRead(BaseModel):
    id: UUID
    title: str
    date: dt.date | None
    registered_count: int
    rating_count: int
    # Sur 5, deux décimales. Vide sans avis.
    average_rating: float | None


class RatingCountRead(BaseModel):
    rating: int
    count: int


class CommentRead(BaseModel):
    rating: int
    comment: str


class OpinionsRead(RatedSessionRead):
    # De 5 à 1, zéros compris.
    ratings: list[RatingCountRead]
    # Ordre sans lien avec les personnes ni les dates.
    comments: list[CommentRead]
