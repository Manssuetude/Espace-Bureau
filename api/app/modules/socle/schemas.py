"""Schémas Pydantic du module socle."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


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


class CodeRequestIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class CodeRequestRead(BaseModel):
    """Même réponse pour toute adresse du domaine : elle ne dit jamais si l'adresse a accès."""

    message: str
    expires_in: int


class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    code: str = Field(min_length=1, max_length=12)


class LoginRead(BaseModel):
    email: str
