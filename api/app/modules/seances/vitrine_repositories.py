"""Vitrine et objectifs d'une commission (EB-024). Seul endroit avec leur SQL."""

import json
from uuid import UUID

from app.modules.seances.commissions_repositories import CommissionsRepository, Row


class ShowcaseRepository(CommissionsRepository):
    def find_showcase(self, commission_id: UUID) -> Row:
        """La commission existe : vérifié avant. Sans ligne de vitrine, elle est vide."""
        return self._rows(
            """
            select c.description, s.activities, coalesce(s.media, '[]'::jsonb) as media
            from public.commissions c
            left join bureau.commission_showcases s on s.commission_id = c.id
            where c.id = :id
            """,
            id=commission_id,
        )[0]

    def set_description(self, commission_id: UUID, description: str) -> None:
        self._write(
            "update public.commissions set description = :description, updated_at = timezone('utc', now()) "
            "where id = :id and description is distinct from :description",
            id=commission_id,
            description=description,
        )

    def save_showcase(self, commission_id: UUID, activities: str | None, media: list[dict[str, str]]) -> None:
        self._write(
            """
            insert into bureau.commission_showcases as s (commission_id, activities, media)
            values (:id, :activities, cast(:media as jsonb))
            on conflict (commission_id) do update set activities = excluded.activities, media = excluded.media
            where (s.activities, s.media) is distinct from (excluded.activities, excluded.media)
            """,
            id=commission_id,
            activities=activities,
            media=json.dumps(media),
        )

    def find_objective_year(self, commission_id: UUID, objective_id: UUID) -> int | None:
        """Vide si l'objectif n'est pas à cette commission."""
        rows = self._rows(
            "select year from bureau.commission_objectives "
            "where id = :id and commission_id = :commission_id for update",
            id=objective_id,
            commission_id=commission_id,
        )
        return rows[0]["year"] if rows else None

    def create_objective(self, commission_id: UUID, year: int, title: str, actor_id: UUID) -> UUID:
        return self._rows(
            "insert into bureau.commission_objectives (commission_id, year, title, created_by) "
            "values (:commission_id, :year, :title, :actor) returning id",
            commission_id=commission_id,
            year=year,
            title=title,
            actor=actor_id,
        )[0]["id"]

    def update_objective(self, objective_id: UUID, year: int, title: str, status: str) -> None:
        self._write(
            "update bureau.commission_objectives set year = :year, title = :title, status = :status where id = :id",
            id=objective_id,
            year=year,
            title=title,
            status=status,
        )
