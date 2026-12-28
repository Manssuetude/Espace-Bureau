"""Schémas Pydantic du module socle."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class RightRead(BaseModel):
    module: str
    part: str
    level: Literal["none", "read", "write"]
    commission_id: UUID | None = None


class MyRightsRead(BaseModel):
    """Droits calculés de la personne connectée, pour adapter la navigation du front."""

    user_id: UUID
    email: str
    is_admin: bool
    rights: list[RightRead]
    navigation: list[Literal["accueil", "seances", "membres", "tresorerie", "plus"]]
