"""Accès aux données des invitations à une séance (EB-037). Seul endroit avec du SQL pour elles.

`session_invites` garde des heures UTC sans fuseau, comme l'Espace Membre qui valide le lien.
"""

from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

Row = dict[str, Any]


@dataclass(frozen=True)
class AccountRow:
    id: UUID
    email: str
    is_guest: bool
    is_refused: bool


@dataclass(frozen=True)
class InvitationRow:
    """De quoi écrire le mail. `code` ouvre l'accès : jamais dans une réponse de l'API ni dans un log."""

    id: UUID
    code: str
    email: str
    session_id: UUID
    session_title: str
    session_date: date | None
    start_time: time | None
    session_status: str
    status: str
    expires_at: datetime


class InvitationsRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _rows(self, sql: str, **params: Any) -> list[Row]:
        return [dict(row) for row in self.db.execute(text(sql), params).mappings()]

    # -- Lecture ------------------------------------------------------------------------------
    def list_unanswered(self) -> list[Row]:
        """Liens non utilisés des séances pas encore terminées, expirés compris. Jamais le code."""
        return self._rows(
            """
            select i.id, i.email, i.session_id, btrim(s.title) as session_title, s.date as session_date,
                   i.expires_at at time zone 'utc' as expires_at,
                   i.status = 'expired' or i.expires_at <= timezone('utc', now()) as is_expired,
                   i.created_at at time zone 'utc' as created_at,
                   nullif(btrim(concat_ws(' ', c.first_name, c.last_name)), '') as created_by_name
            from public.session_invites i
            join public.sessions s on s.id = i.session_id
            join bureau.v_sessions v on v.session_id = s.id
            left join public.users c on c.id = i.created_by
            where i.status in ('pending', 'expired') and v.status in ('upcoming', 'ongoing')
            order by s.date nulls last, lower(i.email), i.id
            """
        )

    def list_open_sessions(self) -> list[Row]:
        return self._rows(
            """
            select s.id, btrim(s.title) as title, s.date, s.start_time, v.registered_count, s.max_participants
            from public.sessions s join bureau.v_sessions v on v.session_id = s.id
            where v.status = 'upcoming' order by s.date nulls last, s.start_time nulls last, s.id
            """
        )

    def find_session_status(self, session_id: UUID) -> str | None:
        return self.db.execute(
            text("select status from bureau.v_sessions where session_id = :id"), {"id": session_id}
        ).scalar()

    def find_account(self, email: str) -> AccountRow | None:
        row = (
            self.db.execute(
                text(
                    """
                    select u.id, u.email, u.role = 'guest' as is_guest,
                           coalesce(d.decision = 'refused', false) as is_refused
                    from public.users u
                    left join lateral (
                      select decision from public.guest_decisions where guest_user_id = u.id
                      order by decided_at desc, id limit 1
                    ) d on true
                    where lower(u.email) = lower(:email)
                    """
                ),
                {"email": email},
            )
            .mappings()
            .first()
        )
        return AccountRow(**row) if row else None

    def count_remaining(self, email: str) -> int:
        """Invitations que cette adresse peut encore recevoir.

        Le compte vient de guest_invitation_counts, vue de l'EM. Elle ne connaît que les comptes : avant le
        premier lien ouvert, même règle sur l'adresse (3, sans levée possible).
        """
        return self.db.execute(
            text(
                """
                select coalesce(
                  (select c.remaining from public.guest_invitation_counts c
                   join public.users u on u.id = c.guest_user_id where lower(u.email) = lower(:email)),
                  greatest(3 - (select count(*) from public.session_invites
                                where lower(email) = lower(:email) and status <> 'cancelled'), 0))
                """
            ),
            {"email": email},
        ).scalar_one()

    def is_invited_or_registered(self, email: str, session_id: UUID) -> bool:
        """Lien encore valable, lien déjà utilisé, ou inscription à cette séance."""
        return self.db.execute(
            text(
                """
                select exists (
                  select 1 from public.session_invites
                  where lower(email) = lower(:email) and session_id = :session
                    and (status = 'used' or (status = 'pending' and expires_at > timezone('utc', now())))
                ) or exists (
                  select 1 from public.session_registrations r join public.users u on u.id = r.user_id
                  where lower(u.email) = lower(:email) and r.session_id = :session
                )
                """
            ),
            {"email": email, "session": session_id},
        ).scalar_one()

    def find_invitation(self, invitation_id: UUID, lock: bool = False) -> InvitationRow | None:
        if lock:
            self.db.execute(
                text("select 1 from public.session_invites where id = :id for update"), {"id": invitation_id}
            )
        rows = self._rows(
            """
            select i.id, i.code, i.email, i.session_id, btrim(s.title) as session_title, s.date as session_date,
                   s.start_time, v.status as session_status, i.status, i.expires_at at time zone 'utc' as expires_at
            from public.session_invites i
            join public.sessions s on s.id = i.session_id
            join bureau.v_sessions v on v.session_id = s.id
            where i.id = :id
            """,
            id=invitation_id,
        )
        return InvitationRow(**rows[0]) if rows else None

    # -- Écriture -----------------------------------------------------------------------------
    def create_invitation(
        self, email: str, session_id: UUID, code: str, origin: str, expires_at: datetime, actor_id: UUID
    ) -> UUID:
        invitation_id = uuid4()
        self.db.execute(
            text(
                "insert into public.session_invites "
                "(id, code, email, session_id, created_by, expires_at, status, origin, created_at, updated_at) "
                "values (:id, :code, :email, :session, :actor, cast(:expires_at as timestamptz) at time zone 'utc', "
                "'pending', :origin, timezone('utc', now()), timezone('utc', now()))"
            ),
            {
                "id": invitation_id,
                "code": code,
                "email": email,
                "session": session_id,
                "actor": actor_id,
                "expires_at": expires_at,
                "origin": origin,
            },
        )
        return invitation_id

    def cancel_invitation(self, invitation_id: UUID) -> None:
        self.db.execute(
            text(
                "update public.session_invites set status = 'cancelled', updated_at = timezone('utc', now()) "
                "where id = :id"
            ),
            {"id": invitation_id},
        )
