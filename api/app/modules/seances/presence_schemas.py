"""Champs du QR de présence (EB-028). Le secret n'est jamais renvoyé."""

from datetime import datetime

from pydantic import BaseModel


class QrWindowRead(BaseModel):
    opened_at: datetime
    closes_at: datetime
    remaining_seconds: int
    # Adresse de la page de scan de l'Espace Membre, avec le code du moment.
    url: str
    # Avant le prochain code.
    refresh_in_seconds: int


class QrRead(BaseModel):
    # Durée d'une ouverture, réglée dans les paramètres.
    duration_minutes: int
    # Vide : le QR est fermé.
    window: QrWindowRead | None
