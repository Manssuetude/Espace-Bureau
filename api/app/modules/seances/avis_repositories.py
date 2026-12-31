"""Accès aux avis (EB-033). Seul endroit avec du SQL pour eux.

Anonymat : un avis est sur la ligne d'inscription d'un membre. Aucune requête n'en sort `user_id`, `id` ni
date, et les commentaires sont triés sur leur propre texte.
"""

from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

Row = dict[str, Any]

SESSIONS = """
    select s.id, btrim(s.title) as title, s.date, v.registered_count, v.rating_count, v.average_rating
    from public.sessions s join bureau.v_sessions v on v.session_id = s.id
"""


class OpinionsRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _rows(self, sql: str, **params: Any) -> list[Row]:
        return [dict(row) for row in self.db.execute(text(sql), params).mappings()]

    def list_sessions(self) -> list[Row]:
        return self._rows(
            f"{SESSIONS} where v.status = 'completed' or v.rating_count > 0 order by s.date desc nulls last, s.id"
        )

    def find_session(self, session_id: UUID) -> Row | None:
        rows = self._rows(f"{SESSIONS} where s.id = :id", id=session_id)
        return rows[0] if rows else None

    def count_ratings(self, session_id: UUID) -> list[Row]:
        return self._rows(
            "select n as rating, count(r.id) as count from generate_series(1, 5) n "
            "left join public.session_registrations r on r.session_id = :id and r.rating = n "
            "group by n order by n desc",
            id=session_id,
        )

    def list_comments(self, session_id: UUID) -> list[Row]:
        return self._rows(
            "select r.rating, btrim(r.comment) as comment from public.session_registrations r "
            "where r.session_id = :id and r.rating is not null and btrim(r.comment) <> '' "
            "order by r.rating desc, md5(r.comment)",
            id=session_id,
        )
