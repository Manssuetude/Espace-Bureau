"""Accès aux données des séances (EB-025). Seul endroit avec du SQL pour elles.

Jamais de DELETE : une séance s'annule. Les inscrits sont comptés par bureau.v_sessions, sur
session_registrations. Les anciens compteurs de `sessions` ne sont ni lus ni écrits.
"""

from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

Row = dict[str, Any]

SESSIONS = """
    select s.id, btrim(s.title) as title, nullif(btrim(s.theme), '') as theme, s.type, s.date, s.start_time,
           s.end_time, coalesce(s.is_online, false) as is_online, s.location_id,
           coalesce(nullif(btrim(l.name), ''), l.address, s.location_address) as location_name,
           s.max_participants, s.description, coalesce(l.address, s.location_address) as location_address,
           coalesce(l.instructions, s.location_instructions) as location_instructions,
           v.status, v.registered_count, v.member_count, v.guest_count
    from public.sessions s
    join bureau.v_sessions v on v.session_id = s.id
    left join public.locations l on l.id = s.location_id
"""


@dataclass(frozen=True)
class SessionFields:
    title: str
    theme: str | None
    description: str | None
    type: str
    date: date
    start_time: time
    end_time: time
    is_online: bool
    location_id: UUID | None
    max_participants: int


@dataclass(frozen=True)
class SessionRow:
    id: UUID
    title: str
    date: date | None
    start_time: time | None
    end_time: time | None
    status: str
    registered_count: int


@dataclass(frozen=True)
class RegistrantRow:
    user_id: UUID
    email: str
    name: str


class SeancesRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _rows(self, sql: str, **params: Any) -> list[Row]:
        return [dict(row) for row in self.db.execute(text(sql), params).mappings()]

    # -- Lecture ------------------------------------------------------------------------------
    def list_sessions(self) -> list[Row]:
        return self._rows(f"{SESSIONS} order by s.date desc nulls first, s.start_time desc nulls last, s.id")

    def find_session(self, session_id: UUID) -> Row | None:
        rows = self._rows(f"{SESSIONS} where s.id = :id", id=session_id)
        return rows[0] if rows else None

    def find_cancellation(self, session_id: UUID) -> Row | None:
        rows = self._rows(
            """
            select c.cancelled_at, c.reason,
                   nullif(btrim(concat_ws(' ', u.first_name, u.last_name)), '') as cancelled_by_name
            from bureau.session_cancellations c
            join public.users u on u.id = c.cancelled_by
            where c.session_id = :id
            """,
            id=session_id,
        )
        return rows[0] if rows else None

    def list_not_mailed(self, type_: str, link: str) -> list[str]:
        return list(
            self.db.execute(
                text(
                    "select btrim(concat_ws(' ', u.first_name, u.last_name)) as name from public.notifications n "
                    "join public.users u on u.id = n.recipient_id "
                    "where n.type = :type and n.link = :link and n.email_status in ('queued', 'failed') "
                    "order by lower(u.last_name), lower(u.first_name), u.id"
                ),
                {"type": type_, "link": link},
            ).scalars()
        )

    def list_registered(self, session_id: UUID) -> list[Row]:
        """Par nom. Jamais `rating` ni `comment` : un avis ne se relie pas à une personne."""
        return self._rows(
            """
            select u.id as user_id, coalesce(btrim(u.first_name), '') as first_name,
                   coalesce(btrim(u.last_name), '') as last_name, u.role = 'guest' as is_guest,
                   r.registered_at at time zone 'utc' as registered_at, r.source
            from public.session_registrations r
            join public.users u on u.id = r.user_id
            where r.session_id = :id
            order by lower(u.last_name), lower(u.first_name), u.id
            """,
            id=session_id,
        )

    def list_location_options(self) -> list[Row]:
        return self._rows(
            "select id, coalesce(nullif(btrim(name), ''), address) as name from public.locations order by 2, id"
        )

    def list_theme_titles(self) -> list[str]:
        return list(
            self.db.execute(
                text("select distinct btrim(title) from public.themes where status = 'approved' order by 1")
            ).scalars()
        )

    # -- Écriture -----------------------------------------------------------------------------
    def lock_session(self, session_id: UUID) -> SessionRow | None:
        """Même verrou que l'inscription dans l'Espace Membre : personne ne s'inscrit entre-temps."""
        self.db.execute(
            text("select pg_advisory_xact_lock(hashtextextended(cast(:id as text), 0))"), {"id": str(session_id)}
        )
        self.db.execute(text("select 1 from public.sessions where id = :id for update"), {"id": session_id})
        row = self.db.execute(
            text(
                "select s.id, btrim(s.title) as title, s.date, s.start_time, s.end_time, v.status, "
                "v.registered_count from public.sessions s join bureau.v_sessions v on v.session_id = s.id "
                "where s.id = :id"
            ),
            {"id": session_id},
        ).first()
        return SessionRow(**row._mapping) if row else None

    def location_exists(self, location_id: UUID) -> bool:
        return self.db.execute(
            text("select exists (select 1 from public.locations where id = :id)"), {"id": location_id}
        ).scalar_one()

    def create_session(self, fields: SessionFields) -> UUID:
        """`active_members_at_creation` : même compte que l'Espace Membre, qui s'en sert encore."""
        return self.db.execute(
            text(
                """
                insert into public.sessions (id, title, theme, description, type, date, start_time, end_time,
                  is_online, location_id, max_participants, status, rating_reminder_sent, registered,
                  active_members_at_creation, created_at, updated_at)
                values (gen_random_uuid(), :title, :theme, :description, :type, :date, :start_time, :end_time,
                  :is_online, :location_id, :max_participants, 'upcoming', false, 0,
                  (select count(*) from public.users where status = 'active' and role <> 'guest'),
                  timezone('utc', now()), timezone('utc', now()))
                returning id
                """
            ),
            vars(fields),
        ).scalar_one()

    def update_session(self, session_id: UUID, fields: SessionFields) -> None:
        self.db.execute(
            text(
                """
                update public.sessions set title = :title, theme = :theme, description = :description, type = :type,
                  date = :date, start_time = :start_time, end_time = :end_time, is_online = :is_online,
                  location_id = :location_id, max_participants = :max_participants,
                  -- Anciennes adresses en texte libre : remplacées par la salle choisie.
                  location_address = null, location_instructions = null, updated_at = timezone('utc', now())
                where id = :id
                """
            ),
            {**vars(fields), "id": session_id},
        )
        # L'Espace Membre lit encore l'état enregistré.
        self.db.execute(
            text(
                "update public.sessions s set status = v.status from bureau.v_sessions v "
                "where s.id = :id and v.session_id = s.id and s.status <> v.status"
            ),
            {"id": session_id},
        )

    def cancel_session(self, session_id: UUID, reason: str, actor_id: UUID, now: datetime) -> None:
        """La raison est lue par l'Espace Membre (bureau.v_annulations_seances), sans l'auteur."""
        self.db.execute(
            text("update public.sessions set status = 'cancelled', updated_at = timezone('utc', now()) where id = :id"),
            {"id": session_id},
        )
        self.db.execute(
            text(
                "insert into bureau.session_cancellations (session_id, reason, cancelled_by, cancelled_at) "
                "values (:id, :reason, :actor, :now) on conflict (session_id) do update "
                "set reason = excluded.reason, cancelled_by = excluded.cancelled_by, "
                "cancelled_at = excluded.cancelled_at"
            ),
            {"id": session_id, "reason": reason, "actor": actor_id, "now": now},
        )

    def list_registrants(self, session_id: UUID) -> list[RegistrantRow]:
        rows = self.db.execute(
            text(
                "select u.id as user_id, u.email, btrim(concat_ws(' ', u.first_name, u.last_name)) as name "
                "from public.session_registrations r join public.users u on u.id = r.user_id "
                "where r.session_id = :id order by r.registered_at, u.id"
            ),
            {"id": session_id},
        ).mappings()
        return [RegistrantRow(**row) for row in rows]
