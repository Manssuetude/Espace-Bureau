"""Schémas Pydantic du journal d'audit (EB-012). Aucune valeur masquée n'y entre."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

Action = Literal["insert", "update", "delete"]


class JournalPersonRead(BaseModel):
    user_id: UUID
    name: str


class JournalLineRead(BaseModel):
    id: int
    at: datetime
    # Vide : la base ne connaît pas l'auteur (écritures de l'EM jusqu'à EM-084, migrations).
    author: JournalPersonRead | None
    app: str | None
    action: Action
    module: str | None
    table: str
    title: str
    subject: str | None
    target: JournalPersonRead | None
    reason: str | None


class JournalPageRead(BaseModel):
    items: list[JournalLineRead]
    # À renvoyer dans `before` pour la suite ; vide à la fin.
    next: int | None
    # Noms des filtres reçus par identifiant (lien depuis une fiche).
    person: JournalPersonRead | None
    author: JournalPersonRead | None
    role: str | None


class JournalFieldRead(BaseModel):
    label: str
    before: str | None
    after: str | None
    # Valeur sensible : before et after disent seulement « Renseigné », « Modifié » ou « Effacé ».
    masked: bool


class JournalDetailRead(JournalLineRead):
    fields: list[JournalFieldRead]


class OptionRead(BaseModel):
    value: str
    label: str


class TableOptionRead(OptionRead):
    module: str


class JournalFiltersRead(BaseModel):
    modules: list[OptionRead]
    tables: list[TableOptionRead]
    actions: list[OptionRead]


class PersonSearchItemRead(BaseModel):
    id: UUID
    first_name: str
    last_name: str
    note: str | None


class PersonSearchRead(BaseModel):
    items: list[PersonSearchItemRead]
