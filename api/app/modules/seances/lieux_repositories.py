"""Accès aux données des salles (EB-030). Jamais de DELETE : d'anciennes séances y sont rattachées."""

from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

Row = dict[str, Any]


class LocationsRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_locations(self) -> list[Row]:
        rows = self.db.execute(
            text(
                "select id, nullif(btrim(name), '') as name, address, "
                "nullif(btrim(instructions), '') as instructions from public.locations "
                "order by lower(coalesce(nullif(btrim(name), ''), address)), id"
            )
        ).mappings()
        return [dict(row) for row in rows]

    def create(self, name: str, address: str, instructions: str | None) -> UUID:
        return self.db.execute(
            text(
                "insert into public.locations (id, name, address, instructions, created_at, updated_at) values "
                "(gen_random_uuid(), :name, :address, :instructions, timezone('utc', now()), timezone('utc', now())) "
                "returning id"
            ),
            {"name": name, "address": address, "instructions": instructions},
        ).scalar_one()

    def update(self, location_id: UUID, name: str, address: str, instructions: str | None) -> None:
        """Une nouvelle adresse efface la position : l'Espace Membre afficherait l'ancien point."""
        self.db.execute(
            text(
                """
                update public.locations set name = :name, instructions = :instructions,
                  latitude = case when address = :address then latitude end,
                  longitude = case when address = :address then longitude end,
                  google_place_id = case when address = :address then google_place_id end,
                  address = :address, updated_at = timezone('utc', now())
                where id = :id
                """
            ),
            {"id": location_id, "name": name, "address": address, "instructions": instructions},
        )
