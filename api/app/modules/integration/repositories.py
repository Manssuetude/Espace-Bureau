"""Accès aux données des invités (EB-035, EB-038). Seul endroit avec du SQL pour eux.

Le compte des invitations vient de public.guest_invitation_counts, vue de l'Espace Membre : ne pas le refaire.
"""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.secretariat.repositories import ACCENTS, PLAIN

Row = dict[str, Any]

GUESTS = """
    select u.id, coalesce(btrim(u.first_name), '') as first_name, coalesce(btrim(u.last_name), '') as last_name,
           u.email, u.phone, c.received, c.invitation_limit, c.remaining, a.attended_count,
           case when d.decision = 'refused' then 'refused' when a.attended_count > 0 then 'to_decide'
                else 'waiting' end as state,
           s.title as session_title, s.date as session_date
    from public.users u
    join public.guest_invitation_counts c on c.guest_user_id = u.id
    left join lateral (
      select decision from public.guest_decisions where guest_user_id = u.id order by decided_at desc, id limit 1
    ) d on true
    cross join lateral (
      select count(*) as attended_count from public.session_attendances where user_id = u.id
    ) a
    left join lateral (
      select btrim(s.title) as title, s.date
      from public.session_registrations r join public.sessions s on s.id = r.session_id
      where r.user_id = u.id order by s.date desc nulls last, s.id limit 1
    ) s on true
"""


@dataclass(frozen=True)
class GuestRow:
    id: UUID
    email: str
    first_name: str
    name: str
    is_refused: bool
    remaining: int


class GuestsRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _rows(self, sql: str, **params: Any) -> list[Row]:
        return [dict(row) for row in self.db.execute(text(sql), params).mappings()]

    # -- Lecture ------------------------------------------------------------------------------
    def list_guests(self) -> list[Row]:
        return self._rows(f"{GUESTS} order by lower(u.last_name), lower(u.first_name), u.id")

    def find_guest(self, guest_id: UUID) -> Row | None:
        return next(iter(self._rows(f"{GUESTS} where u.id = :id", id=guest_id)), None)

    def list_accepted(self) -> list[Row]:
        """Invités validés dans l'EB, du plus récent au plus ancien. Ils sont membres."""
        return self._rows(
            """
            select u.id, coalesce(btrim(u.first_name), '') as first_name, coalesce(btrim(u.last_name), '') as last_name,
                   d.decided_at, nullif(btrim(concat_ws(' ', b.first_name, b.last_name)), '') as decided_by_name
            from public.users u
            join lateral (
              select decided_at, decided_by from public.guest_decisions
              where guest_user_id = u.id and decision = 'accepted' order by decided_at desc, id limit 1
            ) d on true
            left join public.users b on b.id = d.decided_by
            where u.role <> 'guest' order by d.decided_at desc, u.id
            """
        )

    def search(self, query: str, limit: int) -> list[Row]:
        """Par le nom, ou par le titre d'une séance où la personne est inscrite. Ni mail ni téléphone."""
        return self._rows(
            """
            with search as (select translate(lower(cast(:query as text)), :accents, :plain) as query),
            guest as (
              select u.id, coalesce(btrim(u.first_name), '') as first_name,
                     coalesce(btrim(u.last_name), '') as last_name
              from public.users u where u.role = 'guest'
            )
            select g.id, g.first_name, g.last_name, coalesce(m.title, l.title) as session_title
            from guest g cross join search q
            left join lateral (
              select btrim(s.title) as title from public.session_registrations r
              join public.sessions s on s.id = r.session_id
              where r.user_id = g.id and position(q.query in translate(lower(s.title), :accents, :plain)) > 0
              order by s.date desc nulls last, s.id limit 1
            ) m on true
            left join lateral (
              select btrim(s.title) as title from public.session_registrations r
              join public.sessions s on s.id = r.session_id
              where r.user_id = g.id order by s.date desc nulls last, s.id limit 1
            ) l on true
            where m.title is not null
               or position(q.query in translate(lower(g.first_name || ' ' || g.last_name), :accents, :plain)) > 0
               or position(q.query in translate(lower(g.last_name || ' ' || g.first_name), :accents, :plain)) > 0
            order by g.last_name, g.first_name, g.id limit :limit
            """,
            query=query,
            accents=ACCENTS,
            plain=PLAIN,
            limit=limit,
        )

    def list_invitations(self, email: str) -> list[Row]:
        """Rattachées par l'adresse, comme dans la vue. Jamais le code de l'invitation."""
        return self._rows(
            """
            select btrim(s.title) as session_title, s.date as session_date, i.status,
                   i.created_at at time zone 'utc' as created_at
            from public.session_invites i join public.sessions s on s.id = i.session_id
            where lower(i.email) = lower(:email)
            order by i.created_at desc nulls last, i.id
            """,
            email=email,
        )

    def list_decisions(self, guest_id: UUID) -> list[Row]:
        return self._rows(
            """
            select d.decision, d.reason, d.decided_at,
                   nullif(btrim(concat_ws(' ', u.first_name, u.last_name)), '') as decided_by_name
            from public.guest_decisions d left join public.users u on u.id = d.decided_by
            where d.guest_user_id = :id order by d.decided_at desc, d.id
            """,
            id=guest_id,
        )

    def list_exceptions(self, guest_id: UUID) -> list[Row]:
        return self._rows(
            """
            select e.reason, e.created_at,
                   nullif(btrim(concat_ws(' ', u.first_name, u.last_name)), '') as granted_by_name
            from public.guest_limit_exceptions e left join public.users u on u.id = e.granted_by
            where e.guest_user_id = :id order by e.created_at desc, e.id
            """,
            id=guest_id,
        )

    # -- Écriture -----------------------------------------------------------------------------
    def lock_guest(self, guest_id: UUID) -> GuestRow | None:
        """Vide si la personne n'est pas, ou plus, invitée."""
        self.db.execute(text("select 1 from public.users where id = :id for update"), {"id": guest_id})
        row = self.find_guest(guest_id)
        if row is None:
            return None
        name = f"{row['first_name']} {row['last_name']}".strip()
        return GuestRow(guest_id, row["email"], row["first_name"], name, row["state"] == "refused", row["remaining"])

    def make_member(self, guest_id: UUID) -> None:
        self.db.execute(
            text(
                "update public.users set role = 'member', status = 'active', member_since = timezone('utc', now()), "
                "updated_at = timezone('utc', now()) where id = :id"
            ),
            {"id": guest_id},
        )

    def create_decision(self, guest_id: UUID, decision: str, reason: str | None, actor_id: UUID) -> None:
        self.db.execute(
            text(
                "insert into public.guest_decisions (guest_user_id, decision, reason, decided_by) "
                "values (:id, :decision, :reason, :actor)"
            ),
            {"id": guest_id, "decision": decision, "reason": reason, "actor": actor_id},
        )

    def add_exception(self, guest_id: UUID, reason: str, actor_id: UUID) -> None:
        """Une invitation de plus."""
        self.db.execute(
            text(
                "insert into public.guest_limit_exceptions (guest_user_id, extra_invitations, reason, granted_by) "
                "values (:id, 1, :reason, :actor)"
            ),
            {"id": guest_id, "reason": reason, "actor": actor_id},
        )
