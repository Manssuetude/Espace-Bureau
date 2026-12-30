"""Schémas Pydantic du module secretariat."""

from uuid import UUID

from pydantic import BaseModel


class MemberSearchItemRead(BaseModel):
    """Champs strictement nécessaires pour reconnaître un membre. Jamais d'adresse, de téléphone, de
    mail ni de contact d'urgence."""

    id: UUID
    first_name: str
    last_name: str
    avatar_url: str | None
    commissions: list[str]


class MemberSearchRead(BaseModel):
    items: list[MemberSearchItemRead]
