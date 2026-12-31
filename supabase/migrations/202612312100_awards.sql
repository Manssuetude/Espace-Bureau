-- =============================================================================
-- EB-036 : Awards gérés depuis l'EB, droit donné par la capacité manage_awards
-- =============================================================================
-- Décisions : docs/decisions/0021-awards.md et 0014-modele-de-droits.md.
-- Prérequis : 202612282100_droits_bureau.sql.
--
-- 1. bureau.v_effective_rights : la capacité manage_awards d'une commission active donne
--    seances.awards à ses membres actuels et à son responsable. Elle n'ouvre pas l'EB : l'accès
--    reste celui de bureau.v_bureau_access (un rôle ou un droit ponctuel).
-- 2. Trigger d'audit sur les 5 tables d'Awards que le Bureau écrit, et sur
--    public.guest_limit_exceptions (EB-035). JAMAIS sur award_nominations ni award_votes.
-- Aucune table, colonne ni contrainte modifiée dans public.
-- =============================================================================

begin;

-- 1. Droits ------------------------------------------------------------------------------------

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
  select holder.user_id, 'seances', 'awards', 'write', null::uuid
  from public.commission_permissions p
  join public.commissions c on c.id = p.commission_id and c.status = 'active'
  cross join lateral (
    select cm.user_id from public.commission_members cm where cm.commission_id = c.id and cm.left_at is null
    union
    select c.leader_id where c.leader_id is not null
  ) holder
  where p.capability = 'manage_awards' and p.revoked_at is null
)
select
  user_id, module, part,
  (array['none', 'read', 'write'])[max(case level when 'write' then 3 when 'read' then 2 else 1 end)] as level,
  commission_id
from sources
group by user_id, module, part, commission_id;

-- 2. Journal d'audit ---------------------------------------------------------------------------

create trigger audit_row after insert or update or delete on public.award_categories
  for each row execute function bureau.audit_row();
create trigger audit_row after insert or update or delete on public.award_winners
  for each row execute function bureau.audit_row();
create trigger audit_row after insert or update or delete on public.user_award_wins
  for each row execute function bureau.audit_row();
create trigger audit_row after insert or update or delete on public.guest_limit_exceptions
  for each row execute function bureau.audit_row();

-- Secret du vote : l'EM ajoute 1 à award_candidates.votes à chaque vote. Journalisée, cette
-- écriture relierait la personne à son choix.
create trigger audit_row after insert or delete on public.award_candidates
  for each row execute function bureau.audit_row();
create trigger audit_row_update after update on public.award_candidates
  for each row
  when (
    (to_jsonb(old) - array['votes', 'nomination_count'])
      is distinct from (to_jsonb(new) - array['votes', 'nomination_count'])
  )
  execute function bureau.audit_row();

-- Les dates d'envoi des mails, posées par le cron de l'EM, ne sont pas des décisions.
create trigger audit_row after insert or delete on public.award_settings
  for each row execute function bureau.audit_row();
create trigger audit_row_update after update on public.award_settings
  for each row
  when (
    (to_jsonb(old) - array['reminder_sent_at', 'teasing_email_sent_at', 'nominations_open_email_sent_at', 'vote_open_email_sent_at', 'updated_at'])
      is distinct from
    (to_jsonb(new) - array['reminder_sent_at', 'teasing_email_sent_at', 'nominations_open_email_sent_at', 'vote_open_email_sent_at', 'updated_at'])
  )
  execute function bureau.audit_row();

commit;
