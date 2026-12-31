"""Schémas Pydantic du module socle."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field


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
    # Onglets de l'écran Paramètres que la personne peut lire (EB-015).
    settings_tabs: list[str]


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


class CronRunIn(BaseModel):
    """Lancement manuel (dev) : une tâche précise, ou toutes si vide."""

    task: str | None = Field(default=None, max_length=100)


class TaskOutcomeRead(BaseModel):
    name: str
    status: Literal["succeeded", "failed", "skipped"]
    result: dict[str, int] | None = None
    error_type: str | None = None


class RunRead(BaseModel):
    run_id: UUID
    trigger: Literal["cron", "manuel"]
    run_day: date
    tasks: list[TaskOutcomeRead]


class NotificationRead(BaseModel):
    id: UUID
    domain: str
    type: str
    title: str
    body: str | None
    # Page de l'EB, ou rien.
    link: str | None
    read_at: datetime | None
    created_at: datetime


class MyNotificationsRead(BaseModel):
    items: list[NotificationRead]
    unread_count: int


class MarkAllReadIn(BaseModel):
    # `created_at` de la plus récente affichée.
    until: AwareDatetime
