"""Accès aux données des invités (EB-035). Seul endroit avec du SQL pour eux.

Le compte des invitations vient de public.guest_invitation_counts, vue de l'Espace Membre : ne pas le refaire.
"""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

Row = dict[str, Any]

GUESTS = """
    select u.id, coalesce(btrim(u.first_name), '') as first_name, coalesce(btrim(u.last_name), '') as last_name,
           u.email, case when d.decision = 'refused' then 'refused' else 'pending' end as state,
           c.received, c.invitation_limit, c.remaining,
           (select count(*) from public.session_attendances a where a.user_id = u.id) as attended_count
    from public.users u
    join public.guest_invitation_counts c on c.guest_user_id = u.id
    left join lateral (
      select decision from public.guest_decisions where guest_user_id = u.id order by decided_at desc, id limit 1
    ) d on true
"""


@dataclass(frozen=True)
class GuestRow:
    id: UUID
    email: str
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
        return GuestRow(guest_id, row["email"], name, row["state"] == "refused", row["remaining"])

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
