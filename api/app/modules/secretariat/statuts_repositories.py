"""Statuts des membres (EB-022). `public.users.status` fait foi ; `bureau.member_suspensions` garde
la date, la raison et l'historique."""

from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.modules.seances.commissions_repositories import LEADER_ROLE_CODE


@dataclass(frozen=True)
class PersonRow:
    name: str
    status: str
    # Rôle admin non terminé, même si la personne est suspendue : il revient à la réactivation.
    is_admin: bool


@dataclass(frozen=True)
class SeatRow:
    """Place occupée dans une commission. L'ancien champ `leader_id` compte comme responsable."""

    commission_name: str
    role: str


class StatusRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def lock_member(self, user_id: UUID, today: date) -> PersonRow | None:
        """Un invité n'est pas un membre."""
        row = (
            self.db.execute(
                text(
                    """
                    select btrim(u.first_name || ' ' || u.last_name) as name, u.status, exists (
                      select 1 from bureau.role_assignments ra join bureau.roles r on r.id = ra.role_id and r.is_admin
                      where ra.user_id = u.id and ra.ended_at is null and (ra.ends_on is null or ra.ends_on >= :today)
                    ) as is_admin
                    from public.users u where u.id = :id and u.role <> 'guest'
                    for update of u
                    """
                ),
                {"id": user_id, "today": today},
            )
            .mappings()
            .first()
        )
        return PersonRow(**row) if row else None

    def set_status(self, user_id: UUID, status: str) -> None:
        self.db.execute(
            text("update public.users set status = :status, updated_at = timezone('utc', now()) where id = :id"),
            {"id": user_id, "status": status},
        )

    # -- Suspensions --------------------------------------------------------------------------
    def list_suspensions(self, user_id: UUID) -> list[dict[str, Any]]:
        rows = self.db.execute(
            text(
                """
                select s.id, s.starts_on, s.reason, s.created_at, s.ended_at, s.end_reason,
                       btrim(a.first_name || ' ' || a.last_name) as suspended_by,
                       btrim(e.first_name || ' ' || e.last_name) as ended_by
                from bureau.member_suspensions s
                join public.users a on a.id = s.suspended_by
                left join public.users e on e.id = s.ended_by
                where s.user_id = :id
                order by s.created_at desc, s.id
                """
            ),
            {"id": user_id},
        ).mappings()
        return [dict(row) for row in rows]

    def create_suspension(self, user_id: UUID, starts_on: date, reason: str, actor_id: UUID) -> None:
        self.db.execute(
            text(
                "insert into bureau.member_suspensions (user_id, starts_on, reason, suspended_by) "
                "values (:user_id, :starts_on, :reason, :actor)"
            ),
            {"user_id": user_id, "starts_on": starts_on, "reason": reason, "actor": actor_id},
        )

    def end_suspension(self, user_id: UUID, reason: str, actor_id: UUID) -> None:
        """Aucune ligne si la suspension date d'avant EB-022, ou vient de l'Espace Membre."""
        self.db.execute(
            text(
                "update bureau.member_suspensions set ended_at = now(), ended_by = :actor, end_reason = :reason "
                "where user_id = :user_id and ended_at is null"
            ),
            {"user_id": user_id, "actor": actor_id, "reason": reason},
        )

    # -- Sortie des commissions ---------------------------------------------------------------
    def list_lead_seats(self, user_id: UUID) -> list[SeatRow]:
        """Commissions non archivées dont la personne est responsable ou vice."""
        rows = self.db.execute(
            text(
                """
                select btrim(co.name) as commission_name,
                       case when cm.role = 'vice' then 'vice' else 'leader' end as role
                from public.commissions co
                left join public.commission_members cm
                  on cm.commission_id = co.id and cm.user_id = :id and cm.left_at is null
                where co.kind = 'commission' and co.status <> 'archived'
                  and (cm.role in ('leader', 'vice') or (
                    co.leader_id = :id and not exists (
                      select 1 from public.commission_members other
                      where other.commission_id = co.id and other.role = 'leader' and other.left_at is null)))
                order by lower(btrim(co.name))
                """
            ),
            {"id": user_id},
        ).mappings()
        return [SeatRow(**row) for row in rows]

    def leave_commissions(self, user_id: UUID) -> None:
        """Les lignes se ferment et restent dans l'historique. `leader_id` : ancien champ lu par l'EM."""
        self.db.execute(
            text("update public.commission_members set left_at = now() where user_id = :id and left_at is null"),
            {"id": user_id},
        )
        self.db.execute(
            text(
                "update public.commissions set leader_id = null, updated_at = timezone('utc', now()) "
                "where leader_id = :id"
            ),
            {"id": user_id},
        )

    def list_open_leader_assignments(self, user_id: UUID, today: date) -> list[UUID]:
        return list(
            self.db.execute(
                text(
                    "select ra.id from bureau.role_assignments ra "
                    "join bureau.roles r on r.id = ra.role_id and r.code = :code "
                    "where ra.user_id = :id and ra.ended_at is null and (ra.ends_on is null or ra.ends_on >= :today)"
                ),
                {"id": user_id, "code": LEADER_ROLE_CODE, "today": today},
            ).scalars()
        )
