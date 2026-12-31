"""Fenêtres de présence (EB-028). Seul endroit avec leur SQL.

`attendance_windows` n'a pas de trigger d'audit : il copierait le secret dans le journal. La ligne garde
qui a ouvert, quand, et l'heure de fermeture.
"""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class WindowRow:
    id: UUID
    secret: str
    rotation_seconds: int
    opened_at: datetime
    closes_at: datetime


class PresenceRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def find_open_window(self, session_id: UUID, now: datetime) -> WindowRow | None:
        """Ni fermée, ni dépassée, et la séance n'est pas annulée."""
        row = self.db.execute(
            text(
                """
                select w.id, w.secret, w.rotation_seconds, w.opened_at, w.closes_at
                from public.attendance_windows w
                join public.sessions s on s.id = w.session_id and s.status <> 'cancelled'
                where w.session_id = :id and w.closed_at is null and w.closes_at > :now
                order by w.opened_at desc, w.id limit 1
                """
            ),
            {"id": session_id, "now": now},
        ).first()
        return WindowRow(**row._mapping) if row else None

    def open_window(self, session_id: UUID, secret: str, actor_id: UUID, now: datetime, closes_at: datetime) -> None:
        self.db.execute(
            text(
                "insert into public.attendance_windows (session_id, secret, opened_by, opened_at, closes_at) "
                "values (:id, :secret, :actor, :now, :closes_at)"
            ),
            {"id": session_id, "secret": secret, "actor": actor_id, "now": now, "closes_at": closes_at},
        )

    def close_windows(self, session_id: UUID, now: datetime) -> bool:
        """Faux si aucune n'était ouverte. Une fenêtre dépassée garde `closed_at` vide."""
        result = self.db.execute(
            text(
                "update public.attendance_windows set closed_at = :now "
                "where session_id = :id and closed_at is null and closes_at > :now"
            ),
            {"id": session_id, "now": now},
        )
        return result.rowcount > 0
