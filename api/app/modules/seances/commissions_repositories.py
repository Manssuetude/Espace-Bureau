"""Accès aux données des commissions (EB-010). Seul endroit avec du SQL pour cet écran.

Jamais de DELETE : un départ ou un changement de rôle ferme la ligne (`left_at`), une commission
s'archive. Les dates sans fuseau de l'Espace Membre sont en UTC.
"""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

Row = dict[str, Any]

LEADER_ROLE_CODE = "responsable_commission"

# Responsable : la ligne `leader` de l'équipe, sinon l'ancien champ leader_id de l'Espace Membre.
COMMISSIONS = """
    select c.id, c.name, c.description, c.status = 'archived' as is_archived, c.applications_open,
           c.whatsapp_url, c.drive_url, c.google_group_email, c.archived_at, c.archive_reason,
           nullif(btrim(concat_ws(' ', ab.first_name, ab.last_name)), '') as archived_by_name,
           l.id as leader_user_id, coalesce(l.first_name, '') as leader_first_name,
           coalesce(l.last_name, '') as leader_last_name, lm.user_id is not null as leader_confirmed,
           coalesce((select a.has_access from bureau.v_bureau_access a where a.user_id = l.id), false)
             as leader_has_access,
           v.id as vice_user_id, coalesce(v.first_name, '') as vice_first_name,
           coalesce(v.last_name, '') as vice_last_name,
           (select count(*) from public.commission_members m where m.commission_id = c.id and m.left_at is null)
             as member_count,
           (select count(*) from public.commission_applications p
            where p.commission_id = c.id and p.status = 'pending') as pending_application_count
    from public.commissions c
    left join public.commission_members lm on lm.commission_id = c.id and lm.role = 'leader' and lm.left_at is null
    left join public.users l on l.id = coalesce(lm.user_id, c.leader_id)
    left join public.commission_members vm on vm.commission_id = c.id and vm.role = 'vice' and vm.left_at is null
    left join public.users v on v.id = vm.user_id
    left join public.users ab on ab.id = c.archived_by
    where c.kind = 'commission'
"""


@dataclass(frozen=True)
class CommissionRow:
    id: UUID
    is_archived: bool
    leader_id: UUID | None


@dataclass(frozen=True)
class MemberRow:
    id: UUID
    user_id: UUID
    role: str


class CommissionsRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _rows(self, sql: str, **params: Any) -> list[Row]:
        return [dict(row) for row in self.db.execute(text(sql), params).mappings()]

    def _write(self, sql: str, **params: Any) -> None:
        self.db.execute(text(sql), params)

    # -- Lecture ------------------------------------------------------------------------------
    def list_commissions(self) -> list[Row]:
        return self._rows(COMMISSIONS + " order by lower(btrim(c.name))")

    def find_commission(self, commission_id: UUID) -> Row | None:
        return next(iter(self._rows(COMMISSIONS + " and c.id = :id", id=commission_id)), None)

    def list_team(self, commission_id: UUID) -> list[Row]:
        """Lignes en cours puis anciennes, les plus récentes d'abord."""
        return self._rows(
            """
            select m.id, m.user_id, coalesce(u.first_name, '') as first_name, coalesce(u.last_name, '') as last_name,
                   m.role, m.joined_at at time zone 'utc' as joined_at, m.left_at
            from public.commission_members m
            join public.users u on u.id = m.user_id
            where m.commission_id = :id
            order by m.left_at desc nulls first, array_position(array['leader', 'vice', 'member'], m.role),
                     u.last_name, u.first_name, m.id
            """,
            id=commission_id,
        )

    def list_applications(self, commission_id: UUID) -> list[Row]:
        return self._rows(
            """
            select p.id, p.user_id, coalesce(u.first_name, '') as first_name, coalesce(u.last_name, '') as last_name,
                   p.reason, p.status, p.created_at at time zone 'utc' as created_at,
                   p.reviewed_at at time zone 'utc' as reviewed_at,
                   nullif(btrim(concat_ws(' ', r.first_name, r.last_name)), '') as reviewed_by_name, p.rejection_reason
            from public.commission_applications p
            join public.users u on u.id = p.user_id
            left join public.users r on r.id = p.reviewed_by_id
            where p.commission_id = :id
            order by p.status = 'pending' desc, p.created_at desc, p.id
            """,
            id=commission_id,
        )

    def list_actions(self, commission_id: UUID) -> list[Row]:
        return self._rows(
            """
            select t.id, t.title, nullif(btrim(concat_ws(' ', u.first_name, u.last_name)), '') as owner_name,
                   t.due_on, t.status
            from bureau.tasks t
            left join public.users u on u.id = t.owner_id
            where t.commission_id = :id
            order by t.status = 'done', t.due_on nulls last, t.created_at, t.id
            """,
            id=commission_id,
        )

    def list_objectives(self, commission_id: UUID) -> list[Row]:
        return self._rows(
            "select id, year, title, status, review from bureau.commission_objectives "
            "where commission_id = :id order by year desc, created_at, id",
            id=commission_id,
        )

    def list_capabilities(self, commission_id: UUID) -> list[Row]:
        """Capacités en cours seulement."""
        return self._rows(
            """
            select p.capability, p.created_at as granted_at,
                   nullif(btrim(concat_ws(' ', u.first_name, u.last_name)), '') as granted_by_name
            from public.commission_permissions p
            left join public.users u on u.id = p.granted_by
            where p.commission_id = :id and p.revoked_at is null
            """,
            id=commission_id,
        )

    # -- Contrôles avant écriture ---------------------------------------------------------------
    def still_has_right(
        self, user_id: UUID, module: str, part: str, commission_id: UUID | None, now: datetime, today: date
    ) -> bool:
        """Droit d'écriture relu après l'attente du verrou. Dans les tables et non dans les vues : now() y
        est l'heure de début de la transaction, et un droit retiré pendant l'attente y serait encore actif."""
        found = self.db.execute(
            text(
                """
                select 1 from public.users u
                join bureau.google_accounts ga on ga.user_id = u.id and ga.is_active
                where u.id = :user_id and u.status = 'active' and (
                  exists (
                    select 1 from bureau.role_assignments ra
                    join bureau.roles r on r.id = ra.role_id
                    left join bureau.role_rights rr
                      on rr.role_id = r.id and rr.module = :module and rr.part = :part and rr.level = 'write'
                    where ra.user_id = u.id and ra.ended_at is null and ra.starts_on <= :today
                      and (ra.ends_on is null or ra.ends_on >= :today)
                      and (r.is_admin or (rr.role_id is not null and (
                        ra.commission_id is null or ra.commission_id = cast(:commission_id as uuid))))
                  )
                  or exists (
                    select 1 from bureau.one_off_rights o
                    where o.user_id = u.id and o.module = :module and o.part = :part and o.level = 'write'
                      and o.revoked_at is null and o.starts_at <= :now and (o.expires_at is null or o.expires_at > :now)
                      and (o.commission_id is null or o.commission_id = cast(:commission_id as uuid))
                  )
                )
                """
            ),
            {
                "user_id": user_id,
                "module": module,
                "part": part,
                "commission_id": commission_id,
                "now": now,
                "today": today,
            },
        )
        return found.first() is not None

    def lock_commission(self, commission_id: UUID) -> CommissionRow | None:
        """Ligne verrouillée : l'Espace Membre ne la change pas pendant l'écriture."""
        row = self.db.execute(
            text(
                "select id, status = 'archived' as is_archived, leader_id from public.commissions "
                "where id = :id and kind = 'commission' for update"
            ),
            {"id": commission_id},
        ).first()
        return CommissionRow(**row._mapping) if row else None

    def list_names(self, except_id: UUID | None) -> list[str]:
        """Tous les noms, archivées et Bureau compris : le nom est unique en base."""
        rows = self._rows(
            "select name from public.commissions where id is distinct from cast(:except_id as uuid)",
            except_id=except_id,
        )
        return [row["name"] for row in rows]

    def list_active_members(self, commission_id: UUID) -> list[MemberRow]:
        rows = self._rows(
            "select id, user_id, role from public.commission_members where commission_id = :id and left_at is null",
            id=commission_id,
        )
        return [MemberRow(**row) for row in rows]

    def list_open_leader_assignments(self, commission_id: UUID, today: date) -> list[Row]:
        """Attributions de « Responsable de commission » en cours ou à venir pour cette commission."""
        return self._rows(
            """
            select ra.id, ra.user_id, ra.starts_on <= :today and ra.ends_on is null as is_current
            from bureau.role_assignments ra
            join bureau.roles r on r.id = ra.role_id and r.code = :code
            where ra.commission_id = :id and ra.ended_at is null and (ra.ends_on is null or ra.ends_on >= :today)
            """,
            id=commission_id,
            code=LEADER_ROLE_CODE,
            today=today,
        )

    def find_leader_role_id(self) -> UUID:
        return self.db.execute(
            text("select id from bureau.roles where code = :code"), {"code": LEADER_ROLE_CODE}
        ).scalar_one()

    # -- Écriture -----------------------------------------------------------------------------
    def create_commission(self, name: str, description: str) -> UUID:
        return self.db.execute(
            text(
                "insert into public.commissions (id, name, description, kind, status) "
                "values (gen_random_uuid(), :name, :description, 'commission', 'active') returning id"
            ),
            {"name": name, "description": description},
        ).scalar_one()

    def update_commission(
        self,
        commission_id: UUID,
        name: str,
        description: str,
        applications_open: bool,
        whatsapp_url: str | None,
        drive_url: str | None,
        google_group_email: str | None,
    ) -> None:
        self._write(
            """
            update public.commissions
            set name = :name, description = :description, applications_open = :applications_open,
                whatsapp_url = :whatsapp_url, drive_url = :drive_url, google_group_email = :google_group_email,
                updated_at = timezone('utc', now())
            where id = :id
            """,
            id=commission_id,
            name=name,
            description=description,
            applications_open=applications_open,
            whatsapp_url=whatsapp_url,
            drive_url=drive_url,
            google_group_email=google_group_email,
        )

    def set_leader_id(self, commission_id: UUID, user_id: UUID) -> None:
        """Ancien champ, encore lu par l'Espace Membre jusqu'à EM-026."""
        self._write(
            "update public.commissions set leader_id = :user_id, updated_at = timezone('utc', now()) where id = :id",
            id=commission_id,
            user_id=user_id,
        )

    def archive_commission(self, commission_id: UUID, actor_id: UUID, reason: str) -> None:
        self._write(
            """
            update public.commissions
            set status = 'archived', archived_at = now(), archived_by = :actor, archive_reason = :reason,
                updated_at = timezone('utc', now())
            where id = :id
            """,
            id=commission_id,
            actor=actor_id,
            reason=reason,
        )

    def close_member(self, member_id: UUID) -> None:
        self._write("update public.commission_members set left_at = now() where id = :id", id=member_id)

    def open_member(self, commission_id: UUID, user_id: UUID, role: str) -> None:
        self._write(
            "insert into public.commission_members (id, commission_id, user_id, role) "
            "values (gen_random_uuid(), :commission_id, :user_id, :role)",
            commission_id=commission_id,
            user_id=user_id,
            role=role,
        )
