"""Attributions de rôles et droits ponctuels (EB-009). Jamais de DELETE : ils se terminent ou se révoquent."""

from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import text

from app.modules.socle.write_repositories import SqlRepository


@dataclass(frozen=True)
class AssignmentRow:
    id: UUID
    user_id: UUID
    is_admin: bool
    ends_on: date | None
    ended_at: datetime | None


@dataclass(frozen=True)
class OneOffRow:
    id: UUID
    expires_at: datetime | None
    revoked_at: datetime | None


class AssignmentsRepository(SqlRepository):
    def has_open_assignment(self, user_id: UUID, role_id: UUID, commission_id: UUID | None, today: date) -> bool:
        return self._exists(
            "select 1 from bureau.role_assignments where user_id = :user_id and role_id = :role_id "
            "and commission_id is not distinct from cast(:commission_id as uuid) and ended_at is null "
            "and (ends_on is null or ends_on >= :today)",
            user_id=user_id,
            role_id=role_id,
            commission_id=commission_id,
            today=today,
        )

    def create_assignment(
        self,
        user_id: UUID,
        role_id: UUID,
        commission_id: UUID | None,
        starts_on: date,
        ends_on: date | None,
        actor_id: UUID,
        reason: str,
    ) -> UUID:
        return self.db.execute(
            text(
                "insert into bureau.role_assignments "
                "(user_id, role_id, commission_id, starts_on, ends_on, assigned_by, reason) "
                "values (:user_id, :role_id, :commission_id, :starts_on, :ends_on, :actor, :reason) returning id"
            ),
            {
                "user_id": user_id,
                "role_id": role_id,
                "commission_id": commission_id,
                "starts_on": starts_on,
                "ends_on": ends_on,
                "actor": actor_id,
                "reason": reason,
            },
        ).scalar_one()

    def find_assignment(self, assignment_id: UUID) -> AssignmentRow | None:
        row = self._row(
            "select ra.id, ra.user_id, r.is_admin, ra.ends_on, ra.ended_at from bureau.role_assignments ra "
            "join bureau.roles r on r.id = ra.role_id where ra.id = :id",
            id=assignment_id,
        )
        return AssignmentRow(**row) if row else None

    def end_assignment(self, assignment_id: UUID, actor_id: UUID, reason: str) -> None:
        self.db.execute(
            text(
                "update bureau.role_assignments set ended_at = now(), ended_by = :actor, end_reason = :reason "
                "where id = :id"
            ),
            {"id": assignment_id, "actor": actor_id, "reason": reason},
        )

    # -- Droits ponctuels ---------------------------------------------------------------------
    def has_open_one_off(
        self, user_id: UUID, module: str, part: str, level: str, commission_id: UUID | None, now: datetime
    ) -> bool:
        return self._exists(
            "select 1 from bureau.one_off_rights where user_id = :user_id and module = :module and part = :part "
            "and level = :level and commission_id is not distinct from cast(:commission_id as uuid) "
            "and revoked_at is null and (expires_at is null or expires_at > :now)",
            user_id=user_id,
            module=module,
            part=part,
            level=level,
            commission_id=commission_id,
            now=now,
        )

    def create_one_off(
        self,
        user_id: UUID,
        module: str,
        part: str,
        level: str,
        commission_id: UUID | None,
        expires_at: datetime | None,
        actor_id: UUID,
        reason: str,
    ) -> UUID:
        return self.db.execute(
            text(
                "insert into bureau.one_off_rights "
                "(user_id, module, part, level, commission_id, starts_at, expires_at, granted_by, reason) "
                "values (:user_id, :module, :part, :level, :commission_id, now(), :expires_at, :actor, :reason) "
                "returning id"
            ),
            {
                "user_id": user_id,
                "module": module,
                "part": part,
                "level": level,
                "commission_id": commission_id,
                "expires_at": expires_at,
                "actor": actor_id,
                "reason": reason,
            },
        ).scalar_one()

    def find_one_off(self, right_id: UUID) -> OneOffRow | None:
        row = self._row("select id, expires_at, revoked_at from bureau.one_off_rights where id = :id", id=right_id)
        return OneOffRow(**row) if row else None

    def revoke_one_off(self, right_id: UUID, actor_id: UUID, reason: str) -> None:
        self.db.execute(
            text(
                "update bureau.one_off_rights set revoked_at = now(), revoked_by = :actor, revoke_reason = :reason "
                "where id = :id"
            ),
            {"id": right_id, "actor": actor_id, "reason": reason},
        )
