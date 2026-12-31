"""Schémas Pydantic des paramètres (EB-015)."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.modules.socle.roles_schemas import ReasonIn


class ChoiceOptionRead(BaseModel):
    value: str
    label: str


class ListItemRead(BaseModel):
    value: str
    label: str
    active: bool


class LinkItemRead(BaseModel):
    title: str
    url: str


class SettingRead(BaseModel):
    key: str
    label: str
    help: str
    pending: str | None
    type: Literal["integer", "amount", "text", "flag", "choice", "list", "links"]
    # Bornes, selon le type. `amount` : valeur et bornes en centimes entiers.
    min: int | None = None
    max: int | None = None
    max_length: int | None = None
    options: list[ChoiceOptionRead] | None = None
    value: int | str | bool | list[ListItemRead] | list[LinkItemRead]
    default: int | str | bool | list[ListItemRead] | list[LinkItemRead]
    can_edit: bool
    # Vides tant que personne n'a modifié la valeur.
    updated_at: datetime | None
    updated_by_name: str | None


class SettingsTabRead(BaseModel):
    module: str
    label: str
    settings: list[SettingRead]


class SettingsIn(ReasonIn):
    """Seulement les paramètres modifiés. Le type de chaque valeur est contrôlé par le registre."""

    values: dict[str, Any] = Field(min_length=1, max_length=100)
