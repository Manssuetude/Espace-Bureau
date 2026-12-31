"""Socle des écritures : requêtes, verrou, droit revérifié, auteur et raison au journal."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

Row = dict[str, Any]


@dataclass(frozen=True)
class AdminAssignment:
    """Attribution du rôle admin en cours, d'une personne qui a vraiment accès à l'EB."""

    id: UUID
    user_id: UUID
    ends_on: date | None


class SqlRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _rows(self, sql: str, **params: Any) -> list[Row]:
        return [dict(row) for row in self.db.execute(text(sql), params).mappings()]

    def _row(self, sql: str, **params: Any) -> Row | None:
        row = self.db.execute(text(sql), params).mappings().first()
        return dict(row) if row else None

    def _exists(self, sql: str, **params: Any) -> bool:
        return self.db.execute(text(sql), params).first() is not None


class WriteRepository(SqlRepository):
    """Ce que chaque écriture du Bureau fait autour de sa requête."""

    def lock(self) -> None:
        """Une seule modification des droits à la fois, jusqu'à la fin de la transaction."""
        self.db.execute(text("select pg_advisory_xact_lock(hashtext('bureau.roles'))"))

    def set_audit(self, actor_id: UUID, reason: str) -> None:
        """Réglages lus par le trigger d'audit, pour la transaction en cours."""
        self.db.execute(
            text(
                "select set_config('app.actor_user_id', :actor, true), set_config('app.name', 'eb', true), "
                "set_config('app.reason', :reason, true)"
            ),
            {"actor": str(actor_id), "reason": reason},
        )

    def commit(self) -> None:
        self.db.commit()

    def list_admins(self, today: date) -> list[AdminAssignment]:
        """Lu dans les tables et non dans les vues : elles comparent `ended_at > now()`, or now() est
        l'heure de début de la transaction. Une requête qui a attendu le verrou y verrait encore
        l'admin retiré entre-temps."""
        rows = self._rows(
            """
            select ra.id, ra.user_id, ra.ends_on
            from bureau.role_assignments ra
            join bureau.roles r on r.id = ra.role_id and r.is_admin
            join bureau.google_accounts ga on ga.user_id = ra.user_id and ga.is_active
            join public.users u on u.id = ra.user_id and u.status = 'active'
            where ra.ended_at is null and ra.starts_on <= :today
              and (ra.ends_on is null or ra.ends_on >= :today)
              and lower(ga.workspace_email) like '%@manssuetude.com'
            """,
            today=today,
        )
        return [AdminAssignment(**row) for row in rows]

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
                  or (:module = 'seances' and :part = 'awards' and exists (
                    select 1 from public.commission_permissions p
                    join public.commissions c on c.id = p.commission_id and c.status = 'active'
                    where p.capability = 'manage_awards' and p.revoked_at is null and (c.leader_id = u.id or exists (
                      select 1 from public.commission_members cm
                      where cm.commission_id = c.id and cm.user_id = u.id and cm.left_at is null))
                  ))
                  or (:module = 'seances' and :part in ('seances', 'programme', 'sondages', 'apres_seance') and exists (
                    select 1 from public.commission_permissions p
                    join public.commissions c on c.id = p.commission_id and c.status = 'active'
                    join public.commission_members cm
                      on cm.commission_id = c.id and cm.role = 'leader' and cm.left_at is null
                    where p.capability = 'manage_session_plan' and p.revoked_at is null and cm.user_id = u.id
                  ))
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
