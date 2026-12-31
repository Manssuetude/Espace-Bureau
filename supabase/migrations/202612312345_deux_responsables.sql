-- =============================================================================
-- EB-116 : deux responsables par commission, l'ancien champ leader_id n'est plus lu
-- =============================================================================
-- À appliquer après la migration 4c6e8a0b2d14 de l'EM (commission_members.lead_seat) et après
-- 202612312330_droits_par_defaut (COM-016), dont la vue est reprise ici.
--
-- bureau.v_effective_rights : les Awards viennent des seules lignes de public.commission_members.
-- Un ancien responsable resté dans commissions.leader_id n'a donc plus ce droit.
-- Aucune table, colonne ni contrainte modifiée dans public.

begin;

create or replace view bureau.v_effective_rights
with (security_invoker = true)
as
with sources as (
  select
    ra.user_id, rr.module, rr.part, rr.level,
    case when ra.scope = 'commission' and c.commission_scope then ra.commission_id end as commission_id
  from bureau.v_active_role_assignments ra
  join bureau.role_rights rr on rr.role_id = ra.role_id
  join bureau.rights_catalog c on c.module = rr.module and c.part = rr.part
  union all
  select o.user_id, o.module, o.part, o.level, o.commission_id
  from bureau.one_off_rights o
  where o.starts_at <= now()
    and (o.expires_at is null or o.expires_at > now())
    and (o.revoked_at is null or o.revoked_at > now())
  union all
  -- Même règle que l'EM (award_service.can_manage_awards).
  select cm.user_id, 'seances', 'awards', 'write', null::uuid
  from public.commission_permissions p
  join public.commissions c on c.id = p.commission_id and c.status = 'active'
  join public.commission_members cm on cm.commission_id = c.id and cm.left_at is null
  where p.capability = 'manage_awards' and p.revoked_at is null
  union all
  -- Domaine d'Activités : le responsable seulement, pas les autres membres.
  select cm.user_id, 'seances', d.part, 'write', null::uuid
  from public.commission_permissions p
  join public.commissions c on c.id = p.commission_id and c.status = 'active'
  join public.commission_members cm on cm.commission_id = c.id and cm.role = 'leader' and cm.left_at is null
  cross join (values ('seances'), ('programme'), ('sondages'), ('apres_seance')) as d (part)
  where p.capability = 'manage_session_plan' and p.revoked_at is null
)
select
  user_id, module, part,
  (array['none', 'read', 'write'])[max(case level when 'write' then 3 when 'read' then 2 else 1 end)] as level,
  commission_id
from sources
group by user_id, module, part, commission_id;

commit;
