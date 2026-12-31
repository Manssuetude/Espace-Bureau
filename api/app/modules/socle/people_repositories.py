"""Personnes qui ont accès à l'EB, ou l'ont eu : fiche, adresse reliée, sessions (EB-009)."""

from uuid import UUID

from sqlalchemy import text

from app.modules.socle.write_repositories import Row, SqlRepository

PERSON_ASSIGNMENTS = """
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
"""
PERSON_ONE_OFF_RIGHTS = """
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
"""
PERSON_EFFECTIVE_RIGHTS = """
    select e.module, e.part, e.level, c.name as commission_name
    from bureau.v_effective_rights e
    left join public.commissions c on c.id = e.commission_id
    where e.user_id = :id and e.level <> 'none'
    order by e.module, e.part, c.name nulls first
"""
PERSON_LED_COMMISSIONS = """
    select c.id, c.name from public.commission_members cm
    join public.commissions c on c.id = cm.commission_id and c.kind = 'commission' and c.status = 'active'
    where cm.user_id = :id and cm.role = 'leader' and cm.left_at is null
    order by c.name
"""


class PeopleRepository(SqlRepository):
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
        person["assignments"] = self._rows(PERSON_ASSIGNMENTS, id=user_id)
        person["one_off_rights"] = self._rows(PERSON_ONE_OFF_RIGHTS, id=user_id)
        person["effective_rights"] = self._rows(PERSON_EFFECTIVE_RIGHTS, id=user_id)
        person["led_commissions"] = self._rows(PERSON_LED_COMMISSIONS, id=user_id)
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
