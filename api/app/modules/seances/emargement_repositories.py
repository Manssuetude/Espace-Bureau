"""Présences aux séances (EB-029). Seul endroit avec leur SQL.

`session_attendances` a un trigger d'audit : chaque présence entre au journal. `session_registrations` n'en a
jamais (anonymat des avis, décision 0020). L'ancien champ `attended` n'est ni lu ni écrit.
"""

from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.secretariat.repositories import ACCENTS, PLAIN

Row = dict[str, Any]


class AttendanceRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _rows(self, sql: str, **params: Any) -> list[Row]:
        return [dict(row) for row in self.db.execute(text(sql), params).mappings()]

    def list_people(self, session_id: UUID) -> list[Row]:
        """Inscrits, et présents sans inscription s'il y en a, par nom."""
        return self._rows(
            """
            select u.id as user_id, coalesce(btrim(u.first_name), '') as first_name,
                   coalesce(btrim(u.last_name), '') as last_name, u.role = 'guest' as is_guest,
                   r.source, a.method, a.recorded_at,
                   nullif(btrim(concat_ws(' ', b.first_name, b.last_name)), '') as recorded_by_name
            from (select user_id, source from public.session_registrations where session_id = :id) r
            full join (select * from public.session_attendances where session_id = :id) a on a.user_id = r.user_id
            join public.users u on u.id = coalesce(r.user_id, a.user_id)
            left join public.users b on b.id = a.recorded_by
            order by lower(u.last_name), lower(u.first_name), u.id
            """,
            id=session_id,
        )

    def search_unregistered(self, session_id: UUID, query: str, limit: int) -> list[Row]:
        """Membres et invités actifs, pas encore inscrits. Même comparaison que la recherche d'un membre."""
        return self._rows(
            """
            with search as (select translate(lower(cast(:query as text)), :accents, :plain) as query),
            person as (
              select u.id as user_id, coalesce(btrim(u.first_name), '') as first_name,
                     coalesce(btrim(u.last_name), '') as last_name, u.role = 'guest' as is_guest
              from public.users u
              where u.status = 'active' and not exists (
                select 1 from public.session_registrations r where r.session_id = :id and r.user_id = u.id)
            )
            select p.* from person p cross join search s
            where position(s.query in translate(lower(p.first_name || ' ' || p.last_name), :accents, :plain)) > 0
               or position(s.query in translate(lower(p.last_name || ' ' || p.first_name), :accents, :plain)) > 0
            order by p.last_name, p.first_name, p.user_id
            limit :limit
            """,
            id=session_id,
            query=query,
            accents=ACCENTS,
            plain=PLAIN,
            limit=limit,
        )

    def registered_ids(self, session_id: UUID) -> set[UUID]:
        rows = self._rows("select user_id from public.session_registrations where session_id = :id", id=session_id)
        return {row["user_id"] for row in rows}

    def is_active_person(self, user_id: UUID) -> bool:
        """Membre ou invité."""
        return bool(self._rows("select 1 from public.users where id = :id and status = 'active'", id=user_id))

    def register_on_site(self, session_id: UUID, user_id: UUID) -> None:
        self.db.execute(
            text(
                "insert into public.session_registrations (id, session_id, user_id, source, registered_at) "
                "values (gen_random_uuid(), :session, :user, 'on_site', timezone('utc', now()))"
            ),
            {"session": session_id, "user": user_id},
        )

    def record(self, session_id: UUID, user_ids: list[UUID], method: str, actor_id: UUID) -> None:
        """Une personne déjà présente, par exemple qui vient de scanner, garde sa première ligne."""
        self.db.execute(
            text(
                "insert into public.session_attendances (session_id, user_id, method, recorded_by) "
                "select :session, person, :method, :actor from unnest(cast(:people as uuid[])) person "
                "on conflict (session_id, user_id) do nothing"
            ),
            {"session": session_id, "people": user_ids, "method": method, "actor": actor_id},
        )

    def find_method(self, session_id: UUID, user_id: UUID) -> str | None:
        """Vide : pas présente."""
        return self.db.execute(
            text("select method from public.session_attendances where session_id = :session and user_id = :user"),
            {"session": session_id, "user": user_id},
        ).scalar_one_or_none()

    def remove(self, session_id: UUID, user_id: UUID) -> None:
        """Le trigger d'audit garde la ligne supprimée. Une des deux seules suppressions d'eb_api (décision 0012)."""
        self.db.execute(
            text("delete from public.session_attendances where session_id = :session and user_id = :user"),
            {"session": session_id, "user": user_id},
        )
