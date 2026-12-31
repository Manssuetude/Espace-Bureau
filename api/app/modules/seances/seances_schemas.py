"""Schémas Pydantic des séances (EB-025). Heures à l'heure de Paris, sans fuseau."""

from datetime import date, datetime, time
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.modules.socle.roles_schemas import ReasonIn

SessionStatus = Literal["upcoming", "ongoing", "completed", "cancelled"]


class SessionSummaryRead(BaseModel):
    id: UUID
    title: str
    theme: str | None
    # Code du paramètre `seances.types_seance`. Le libellé suit le paramètre.
    type: str
    type_label: str
    date: date | None
    start_time: time | None
    end_time: time | None
    is_online: bool
    location_id: UUID | None
    location_name: str | None
    max_participants: int
    # Calculé à l'heure de Paris (bureau.v_sessions), jamais l'état enregistré.
    status: SessionStatus
    registered_count: int


class CancellationRead(BaseModel):
    """Lue dans le journal : `sessions` n'a pas de colonne pour elle. Vide pour une ancienne annulation."""

    cancelled_at: datetime | None
    cancelled_by_name: str | None
    reason: str | None
    # Personnes inscrites dont le mail n'est pas parti : à prévenir autrement.
    not_mailed: list[str]


class SessionPermissionsRead(BaseModel):
    edit: bool


class SessionRead(SessionSummaryRead):
    description: str | None
    location_address: str | None
    location_instructions: str | None
    member_count: int
    guest_count: int
    cancellation: CancellationRead | None
    permissions: SessionPermissionsRead


class RegistrantRead(BaseModel):
    """Le nom seulement : ni coordonnée, ni note, ni commentaire (les avis sont anonymes)."""

    user_id: UUID
    first_name: str
    last_name: str
    registered_at: datetime | None
    source: Literal["app", "on_site"]


class RegistrantsRead(BaseModel):
    members: list[RegistrantRead]
    guests: list[RegistrantRead]


class LocationOptionRead(BaseModel):
    id: UUID
    name: str


class TypeOptionRead(BaseModel):
    value: str
    label: str


class SessionFormRead(BaseModel):
    """De quoi remplir le formulaire de création ou de modification."""

    default_places: int
    locations: list[LocationOptionRead]
    # Types actifs seulement, le premier est proposé.
    types: list[TypeOptionRead]


class SessionFieldsIn(BaseModel):
    title: str = Field(max_length=255)
    description: str = Field(default="", max_length=5000)
    type: str = Field(max_length=50)
    date: date
    start_time: time
    end_time: time
    is_online: bool = False
    location_id: UUID | None = None
    max_participants: int = Field(ge=1, le=200, strict=True)


class NewThemeIn(BaseModel):
    title: str = Field(max_length=255)
    description: str = Field(max_length=2000)


class SessionIn(SessionFieldsIn):
    """Un nouveau thème, ou celui qui a gagné le dernier vote : l'un des deux, jamais les deux."""

    new_theme: NewThemeIn | None = None
    winning_theme_id: UUID | None = None


class SessionUpdateIn(SessionFieldsIn, ReasonIn):
    # Le texte affiché avec la séance. Vide pour une ancienne séance sans thème.
    theme: str = Field(default="", max_length=255)
