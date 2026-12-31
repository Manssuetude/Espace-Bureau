"""Accès aux données des salles (EB-030)."""

from datetime import datetime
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
                """
                select l.id, nullif(btrim(l.name), '') as name, l.address,
                       nullif(btrim(l.instructions), '') as instructions,
                       a.archived_at is not null as is_archived,
                       (select count(*) from public.sessions s where s.location_id = l.id) as session_count,
                       (select count(*) from public.events e where e.location_id = l.id) as event_count
                from public.locations l left join bureau.location_archives a on a.location_id = l.id
                order by lower(coalesce(nullif(btrim(l.name), ''), l.address)), l.id
                """
            )
        ).mappings()
        return [dict(row) for row in rows]

    def lock(self, location_id: UUID) -> Row | None:
        """Verrouille la salle puis la relit : aucune séance ne la prend entre le compte et la suppression."""
        self.db.execute(text("select 1 from public.locations where id = :id for update"), {"id": location_id})
        return next((row for row in self.list_locations() if row["id"] == location_id), None)

    def delete(self, location_id: UUID) -> None:
        """Seulement après `lock` : la base viderait sans prévenir le lieu des séances de cette salle."""
        self.db.execute(text("delete from public.locations where id = :id"), {"id": location_id})

    def set_archived(self, location_id: UUID, archived: bool, actor_id: UUID, now: datetime) -> None:
        self.db.execute(
            text(
                "insert into bureau.location_archives (location_id, archived_at, changed_by) "
                "values (:id, :at, :actor) on conflict (location_id) do update "
                "set archived_at = excluded.archived_at, changed_by = excluded.changed_by"
            ),
            {"id": location_id, "at": now if archived else None, "actor": actor_id},
        )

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
