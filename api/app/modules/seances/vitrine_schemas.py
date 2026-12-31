"""Champs de la vitrine et des objectifs d'une commission (EB-024)."""

from typing import Literal

from pydantic import BaseModel, Field

from app.modules.socle.roles_schemas import ReasonIn


class MediaItem(BaseModel):
    title: str = Field(max_length=100)
    url: str = Field(max_length=500)


class ShowcaseRead(BaseModel):
    description: str | None
    activities: str | None
    media: list[MediaItem]


class ShowcaseIn(ReasonIn):
    """Tous les champs : un texte vide est effacé, sauf la présentation."""

    description: str = Field(max_length=5000)
    activities: str = Field(max_length=5000)
    media: list[MediaItem] = Field(max_length=20)


class ObjectiveCreateIn(ReasonIn):
    year: int
    title: str = Field(max_length=300)


class ObjectiveUpdateIn(ObjectiveCreateIn):
    status: Literal["open", "reached", "missed", "dropped"]
