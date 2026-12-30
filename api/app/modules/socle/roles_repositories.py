"""Accès aux données des rôles et des droits (EB-009). Seul endroit avec du SQL pour cet écran.

Jamais de DELETE : une attribution se termine, un droit ponctuel se révoque, un rôle s'archive.
"""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

Row = dict[str, Any]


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


@dataclass(frozen=True)
class AdminAssignment:
    """Attribution du rôle admin en cours, d'une personne qui a vraiment accès à l'EB."""

    id: UUID
    user_id: UUID
    ends_on: date | None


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


ROLE_SUMMARY = """
    select r.id, r.code, r.name, r.description, r.public_title, r.is_admin, r.scope,
           r.archived_at, r.archive_reason,
           (select count(distinct a.user_id) from bureau.v_active_role_assignments a where a.role_id = r.id)
             as holder_count
    from bureau.roles r
"""


class RolesRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _rows(self, sql: str, **params: Any) -> list[Row]:
        return [dict(row) for row in self.db.execute(text(sql), params).mappings()]

    def _row(self, sql: str, **params: Any) -> Row | None:
        row = self.db.execute(text(sql), params).mappings().first()
        return dict(row) if row else None

    def _exists(self, sql: str, **params: Any) -> bool:
        return self.db.execute(text(sql), params).first() is not None

    # -- Écriture : verrou, auteur, validation ------------------------------------------------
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

    # -- Personnes ----------------------------------------------------------------------------
    def list_people(self) -> list[Row]:
        """Toute personne reliée à une adresse, ou qui a (ou a eu) un rôle ou un droit ponctuel."""
        return self._rows(
            """
            select u.id as user_id, coalesce(u.first_name, '') as first_name, coalesce(u.last_name, '') as last_name,
                   lower(ga.workspace_email) as workspace_email,
                   coalesce(a.is_admin, false) as is_admin, coalesce(a.has_access, false) as has_access,
                   case when ga.user_id is null then 'adresse_non_reliee' else a.refusal end as refusal,
                   array(
                     select distinct r.name from bureau.v_active_role_assignments ra
                     join bureau.roles r on r.id = ra.role_id where ra.user_id = u.id order by r.name
                   ) as roles,
                   (
                     select count(*) from bureau.one_off_rights o
                     where o.user_id = u.id and o.starts_at <= now() and o.revoked_at is null
                       and (o.expires_at is null or o.expires_at > now())
                   ) as one_off_count
            from public.users u
            left join bureau.google_accounts ga on ga.user_id = u.id
            left join bureau.v_bureau_access a on a.user_id = u.id
            where ga.user_id is not null
               or exists (select 1 from bureau.role_assignments ra where ra.user_id = u.id)
               or exists (select 1 from bureau.one_off_rights o where o.user_id = u.id)
            order by last_name, first_name, u.id
            """
        )

    def list_leader_mismatches(self) -> list[Row]:
        return self._rows(
            """
            select m.problem, c.name as commission_name, m.user_id, coalesce(u.first_name, '') as first_name,
                   coalesce(u.last_name, '') as last_name
            from bureau.v_commission_leader_mismatch m
            join public.commissions c on c.id = m.commission_id
            join public.users u on u.id = m.user_id
            order by c.name, m.problem
            """
        )

    def find_person(self, user_id: UUID) -> Row | None:
        """Membre (actif ou suspendu), jamais un invité."""
        person = self._row(
            """
            select u.id as user_id, coalesce(u.first_name, '') as first_name, coalesce(u.last_name, '') as last_name,
                   u.status = 'active' as is_active_member, lower(ga.workspace_email) as workspace_email,
                   coalesce(a.is_admin, false) as is_admin, coalesce(a.has_access, false) as has_access,
                   case when ga.user_id is null then 'adresse_non_reliee' else a.refusal end as refusal
            from public.users u
            left join bureau.google_accounts ga on ga.user_id = u.id
            left join bureau.v_bureau_access a on a.user_id = u.id
            where u.id = :id
              and (u.role <> 'guest' or ga.user_id is not null
                   or exists (select 1 from bureau.role_assignments ra where ra.user_id = u.id)
                   or exists (select 1 from bureau.one_off_rights o where o.user_id = u.id))
            """,
            id=user_id,
        )
        if person is None:
            return None
        person["assignments"] = self._rows(
            """
            select ra.id, ra.role_id, r.name as role_name, r.is_admin as role_is_admin,
                   c.name as commission_name, ra.starts_on, ra.ends_on, ra.reason, ra.created_at,
                   ra.ended_at, ra.end_reason,
                   concat_ws(' ', ab.first_name, ab.last_name) as assigned_by_name,
                   case when eb.id is not null then concat_ws(' ', eb.first_name, eb.last_name) end as ended_by_name,
                   case
                     when ra.ended_at is not null or ra.ends_on < bureau.today_paris() then 'termine'
                     when ra.starts_on > bureau.today_paris() then 'a_venir'
                     else 'en_cours'
                   end as state
            from bureau.role_assignments ra
            join bureau.roles r on r.id = ra.role_id
            join public.users ab on ab.id = ra.assigned_by
            left join public.users eb on eb.id = ra.ended_by
            left join public.commissions c on c.id = ra.commission_id
            where ra.user_id = :id
            order by ra.created_at desc, ra.id
            """,
            id=user_id,
        )
        person["one_off_rights"] = self._rows(
            """
            select o.id, o.module, o.part, k.label, o.level, c.name as commission_name, o.reason, o.starts_at,
                   o.expires_at, o.revoked_at, o.revoke_reason,
                   concat_ws(' ', g.first_name, g.last_name) as granted_by_name,
                   case when rb.id is not null then concat_ws(' ', rb.first_name, rb.last_name) end as revoked_by_name,
                   case when o.revoked_at is not null or o.expires_at <= now() then 'termine' else 'en_cours' end
                     as state
            from bureau.one_off_rights o
            join bureau.rights_catalog k on k.module = o.module and k.part = o.part
            join public.users g on g.id = o.granted_by
            left join public.users rb on rb.id = o.revoked_by
            left join public.commissions c on c.id = o.commission_id
            where o.user_id = :id
            order by o.starts_at desc, o.id
            """,
            id=user_id,
        )
        person["effective_rights"] = self._rows(
            """
            select e.module, e.part, e.level, c.name as commission_name
            from bureau.v_effective_rights e
            left join public.commissions c on c.id = e.commission_id
            where e.user_id = :id and e.level <> 'none'
            order by e.module, e.part, c.name nulls first
            """,
            id=user_id,
        )
        person["led_commissions"] = self._rows(
            """
            select c.id, c.name from public.commission_members cm
            join public.commissions c on c.id = cm.commission_id and c.kind = 'commission' and c.status = 'active'
            where cm.user_id = :id and cm.role = 'leader' and cm.left_at is null
            order by c.name
            """,
            id=user_id,
        )
        return person

    def is_active_member(self, user_id: UUID) -> bool:
        return self._exists(
            "select 1 from public.users where id = :id and status = 'active' and role <> 'guest'", id=user_id
        )

    def leads_commission(self, user_id: UUID, commission_id: UUID) -> bool:
        return self._exists(
            "select 1 from public.commission_members where user_id = :user_id and commission_id = :commission_id "
            "and role = 'leader' and left_at is null",
            user_id=user_id,
            commission_id=commission_id,
        )

    # -- Adresse reliée -----------------------------------------------------------------------
    def find_account_owner(self, email: str) -> UUID | None:
        return self.db.execute(
            text("select user_id from bureau.google_accounts where lower(workspace_email) = :email"), {"email": email}
        ).scalar_one_or_none()

    def link_account(self, user_id: UUID, email: str, actor_id: UUID) -> None:
        """Nouvelle adresse : l'identifiant Google de l'ancienne ne vaut plus."""
        self.db.execute(
            text(
                "insert into bureau.google_accounts (user_id, workspace_email, created_by) "
                "values (:user_id, :email, :actor) "
                "on conflict (user_id) do update set workspace_email = excluded.workspace_email, google_sub = null"
            ),
            {"user_id": user_id, "email": email, "actor": actor_id},
        )

    def revoke_sessions(self, user_id: UUID) -> None:
        self.db.execute(
            text("update bureau.login_sessions set revoked_at = now() where user_id = :id and revoked_at is null"),
            {"id": user_id},
        )

    # -- Attributions -------------------------------------------------------------------------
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
