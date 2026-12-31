"""Accès aux données des candidatures aux commissions (EB-023). Seul endroit avec du SQL pour elles.

Jamais de DELETE : une candidature traitée garde sa décision, son auteur, sa date et la raison du
refus. Les dates sans fuseau de l'Espace Membre sont en UTC.
"""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session


@dataclass(frozen=True)
class ApplicationRow:
    id: UUID
    user_id: UUID
    status: str


@dataclass(frozen=True)
class ApplicantRow:
    email: str
    name: str
    commission_name: str


@dataclass(frozen=True)
class PendingRow:
    id: UUID
    commission_id: UUID
    commission_name: str
    created_at: datetime
    leader_ids: list[UUID]
    vice_id: UUID | None


class ApplicationsRepository:
    def __init__(self, db: Session | Connection) -> None:
        self.db = db

    def lock_application(self, commission_id: UUID, application_id: UUID) -> ApplicationRow | None:
        """Ligne verrouillée : le membre ne la retire pas et personne d'autre ne la traite entre-temps."""
        row = self.db.execute(
            text(
                "select id, user_id, status from public.commission_applications "
                "where id = :id and commission_id = :commission_id for update"
            ),
            {"id": application_id, "commission_id": commission_id},
        ).first()
        return ApplicationRow(**row._mapping) if row else None

    def has_pending(self, commission_id: UUID, user_id: UUID) -> bool:
        return self.db.execute(
            text(
                "select exists (select 1 from public.commission_applications "
                "where commission_id = :commission_id and user_id = :user_id and status = 'pending')"
            ),
            {"commission_id": commission_id, "user_id": user_id},
        ).scalar_one()

    def find_max_members(self, commission_id: UUID) -> int | None:
        return self.db.execute(
            text("select max_members from public.commissions where id = :id"), {"id": commission_id}
        ).scalar_one()

    def find_applicant(self, commission_id: UUID, user_id: UUID) -> ApplicantRow:
        row = self.db.execute(
            text(
                "select u.email, btrim(concat_ws(' ', u.first_name, u.last_name)) as name, "
                "btrim(c.name) as commission_name "
                "from public.users u, public.commissions c where u.id = :user_id and c.id = :commission_id"
            ),
            {"user_id": user_id, "commission_id": commission_id},
        ).one()
        return ApplicantRow(**row._mapping)

    def decide(self, application_id: UUID, status: str, reviewer_id: UUID, rejection_reason: str | None) -> None:
        self.db.execute(
            text(
                "update public.commission_applications set status = :status, reviewed_by_id = :reviewer, "
                "reviewed_at = timezone('utc', now()), rejection_reason = :reason where id = :id"
            ),
            {"id": application_id, "status": status, "reviewer": reviewer_id, "reason": rejection_reason},
        )

    # -- Rappels ------------------------------------------------------------------------------
    def list_pending(self) -> list[PendingRow]:
        """Candidatures en attente des commissions actives, avec les responsables et le vice actifs."""
        rows = self.db.execute(
            text(
                """
                select p.id, p.commission_id, btrim(c.name) as commission_name,
                       p.created_at at time zone 'utc' as created_at, v.id as vice_id,
                       array(
                         select l.id from public.commission_members lm
                         join public.users l on l.id = lm.user_id and l.status = 'active'
                         where lm.commission_id = c.id and lm.role = 'leader' and lm.left_at is null
                         order by coalesce(lm.lead_seat, 1)
                       ) as leader_ids
                from public.commission_applications p
                join public.commissions c on c.id = p.commission_id and c.kind = 'commission' and c.status <> 'archived'
                left join public.commission_members vm
                  on vm.commission_id = c.id and vm.role = 'vice' and vm.left_at is null
                left join public.users v on v.id = vm.user_id and v.status = 'active'
                where p.status = 'pending'
                order by p.created_at, p.id
                """
            )
        ).mappings()
        return [PendingRow(**row) for row in rows]

    def list_bureau(self) -> list[UUID]:
        """Qui gère toutes les commissions dans l'EB : admin, ou modification sur `seances.commissions`."""
        return list(
            self.db.execute(
                text(
                    """
                    select a.user_id from bureau.v_bureau_access a
                    where a.has_access and (a.is_admin or exists (
                      select 1 from bureau.v_effective_rights r
                      where r.user_id = a.user_id and r.module = 'seances' and r.part = 'commissions'
                        and r.level = 'write' and r.commission_id is null))
                    """
                )
            ).scalars()
        )
