"""Accès aux données des rôles et des droits (EB-009).

Jamais de DELETE : une attribution se termine, un droit ponctuel se révoque, un rôle s'archive.
"""

from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from app.modules.socle.assignments_repositories import AssignmentsRepository
from app.modules.socle.people_repositories import PeopleRepository
from app.modules.socle.write_repositories import Row, WriteRepository


@dataclass(frozen=True)
class RoleRow:
    id: UUID
    name: str
    is_admin: bool
    scope: str
    archived_at: datetime | None


@dataclass(frozen=True)
class CatalogRow:
    module: str
    part: str
    label: str
    kind: str
    commission_scope: bool


def list_writers(db: Session | Connection, module: str, part: str) -> list[UUID]:
    """Qui modifie toute une partie dans l'EB : admin, ou droit de modification sans limite de commission."""
    return list(
        db.execute(
            text(
                """
                select a.user_id from bureau.v_bureau_access a
                where a.has_access and (a.is_admin or exists (
                  select 1 from bureau.v_effective_rights r
                  where r.user_id = a.user_id and r.module = :module and r.part = :part
                    and r.level = 'write' and r.commission_id is null))
                """
            ),
            {"module": module, "part": part},
        ).scalars()
    )


ROLE_SUMMARY = """
    select r.id, r.code, r.name, r.description, r.public_title, r.is_admin, r.scope,
           r.archived_at, r.archive_reason,
           (select count(distinct a.user_id) from bureau.v_active_role_assignments a where a.role_id = r.id)
             as holder_count
    from bureau.roles r
"""


class RolesRepository(WriteRepository, PeopleRepository, AssignmentsRepository):
    """Rôles, plus les écritures, personnes et attributions dont les services ont besoin."""

    # -- Liste des parties, commissions -------------------------------------------------------
    def list_catalog(self) -> list[CatalogRow]:
        rows = self._rows(
            "select module, part, label, kind, commission_scope from bureau.rights_catalog order by module, kind, label"
        )
        return [CatalogRow(**row) for row in rows]

    def list_commissions(self) -> list[Row]:
        return self._rows(
            "select id, name from public.commissions where kind = 'commission' and status = 'active' order by name"
        )

    def is_active_commission(self, commission_id: UUID) -> bool:
        return self._exists(
            "select 1 from public.commissions where id = :id and kind = 'commission' and status = 'active'",
            id=commission_id,
        )

    # -- Rôles --------------------------------------------------------------------------------
    def list_roles(self) -> list[Row]:
        return self._rows(ROLE_SUMMARY + " order by r.is_admin desc, r.name")

    def find_role_detail(self, role_id: UUID) -> Row | None:
        role = self._row(ROLE_SUMMARY + " where r.id = :id", id=role_id)
        if role is None:
            return None
        role["rights"] = self._rows(
            "select module, part, level from bureau.role_rights where role_id = :id order by module, part", id=role_id
        )
        role["holders"] = self._rows(
            """
            select ra.id as assignment_id, ra.user_id, coalesce(u.first_name, '') as first_name,
                   coalesce(u.last_name, '') as last_name, c.name as commission_name, ra.starts_on, ra.ends_on
            from bureau.role_assignments ra
            join public.users u on u.id = ra.user_id
            left join public.commissions c on c.id = ra.commission_id
            where ra.role_id = :id and ra.ended_at is null
              and (ra.ends_on is null or ra.ends_on >= bureau.today_paris())
            order by u.last_name, u.first_name, ra.starts_on
            """,
            id=role_id,
        )
        return role

    def find_role(self, role_id: UUID) -> RoleRow | None:
        row = self._row("select id, name, is_admin, scope, archived_at from bureau.roles where id = :id", id=role_id)
        return RoleRow(**row) if row else None

    def list_role_names(self, except_role_id: UUID | None) -> list[str]:
        """Noms des autres rôles, archivés compris."""
        rows = self._rows(
            "select name from bureau.roles where id is distinct from cast(:except_id as uuid)", except_id=except_role_id
        )
        return [row["name"] for row in rows]

    def role_code_taken(self, code: str) -> bool:
        return self._exists("select 1 from bureau.roles where code = :code", code=code)

    def create_role(
        self, code: str, name: str, description: str | None, public_title: str | None, actor_id: UUID
    ) -> UUID:
        return self.db.execute(
            text(
                "insert into bureau.roles (code, name, description, public_title, created_by) "
                "values (:code, :name, :description, :public_title, :actor) returning id"
            ),
            {
                "code": code,
                "name": name,
                "description": description,
                "public_title": public_title,
                "actor": actor_id,
            },
        ).scalar_one()

    def update_role(self, role_id: UUID, name: str, description: str | None, public_title: str | None) -> None:
        self.db.execute(
            text(
                "update bureau.roles set name = :name, description = :description, public_title = :public_title "
                "where id = :id"
            ),
            {"id": role_id, "name": name, "description": description, "public_title": public_title},
        )

    def set_role_right(self, role_id: UUID, module: str, part: str, level: str) -> None:
        self.db.execute(
            text(
                "insert into bureau.role_rights (role_id, module, part, level) values (:id, :module, :part, :level) "
                "on conflict (role_id, module, part) do update set level = excluded.level"
            ),
            {"id": role_id, "module": module, "part": part, "level": level},
        )

    def role_is_used(self, role_id: UUID, today: date) -> bool:
        """Attribution en cours ou à venir."""
        return self._exists(
            "select 1 from bureau.role_assignments where role_id = :id and ended_at is null "
            "and (ends_on is null or ends_on >= :today)",
            id=role_id,
            today=today,
        )

    def archive_role(self, role_id: UUID, actor_id: UUID, reason: str) -> None:
        self.db.execute(
            text(
                "update bureau.roles set archived_at = now(), archived_by = :actor, archive_reason = :reason "
                "where id = :id"
            ),
            {"id": role_id, "actor": actor_id, "reason": reason},
        )

    def restore_role(self, role_id: UUID) -> None:
        self.db.execute(
            text(
                "update bureau.roles set archived_at = null, archived_by = null, archive_reason = null where id = :id"
            ),
            {"id": role_id},
        )
