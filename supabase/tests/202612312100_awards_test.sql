-- Vérification de la migration 202612312100_awards.sql (EB-036).
-- À lancer après la migration, avec postgres :
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202612312100_awards_test.sql
-- Tout se passe dans une transaction annulée : aucune donnée ne reste. Données fictives.

begin;

grant eb_api to current_user with inherit false, set true;

do $$
declare
  v_table text;
begin
  if exists (
    select 1 from pg_trigger t join pg_proc p on p.oid = t.tgfoid
    where p.proname = 'audit_row' and t.tgrelid in ('public.award_votes'::regclass, 'public.award_nominations'::regclass)
  ) then
    raise exception 'ECHEC secret du vote : trigger d''audit sur les votes ou les nominations';
  end if;
  foreach v_table in array array[
    'award_categories', 'award_candidates', 'award_settings', 'award_winners', 'user_award_wins', 'guest_limit_exceptions'
  ] loop
    if not exists (
      select 1 from pg_trigger t where t.tgrelid = ('public.' || v_table)::regclass and t.tgname = 'audit_row'
    ) then
      raise exception 'ECHEC public.% sans trigger d''audit', v_table;
    end if;
  end loop;
  raise notice 'OK journal sur les 6 tables, jamais sur les votes ni les nominations';
end
$$;

insert into public.users (id, email, first_name, last_name, role, status) values
  ('00000000-0000-4000-8000-0000000000e1', 'fictif.membre@example.test', 'Fictif', 'Membre', 'member', 'active'),
  ('00000000-0000-4000-8000-0000000000e2', 'fictif.parti@example.test', 'Fictif', 'Parti', 'member', 'active');
insert into public.commissions (id, name, kind) values
  ('00000000-0000-4000-8000-0000000000c1', 'Commission fictive', 'commission');
insert into public.commission_members (id, commission_id, user_id, role, left_at) values
  (gen_random_uuid(), '00000000-0000-4000-8000-0000000000c1', '00000000-0000-4000-8000-0000000000e1', 'member', null),
  (gen_random_uuid(), '00000000-0000-4000-8000-0000000000c1', '00000000-0000-4000-8000-0000000000e2', 'member', now());

set local role eb_api;
select set_config('app.name', 'eb', true),
       set_config('app.actor_user_id', '00000000-0000-4000-8000-0000000000e1', true),
       set_config('app.reason', 'Raison fictive', true);

insert into public.commission_permissions (commission_id, capability, granted_by)
values ('00000000-0000-4000-8000-0000000000c1', 'manage_awards', '00000000-0000-4000-8000-0000000000e1');

do $$
declare
  v_holders uuid[];
begin
  select array_agg(user_id) into v_holders from bureau.v_effective_rights
  where part = 'awards' and level = 'write'
    and user_id in ('00000000-0000-4000-8000-0000000000e1', '00000000-0000-4000-8000-0000000000e2');
  if v_holders is distinct from array['00000000-0000-4000-8000-0000000000e1'::uuid] then
    raise exception 'ECHEC capacité : % (attendu : le membre actuel seulement)', v_holders;
  end if;

  update public.commission_permissions set revoked_at = now()
  where commission_id = '00000000-0000-4000-8000-0000000000c1';
  if exists (
    select 1 from bureau.v_effective_rights
    where part = 'awards' and user_id = '00000000-0000-4000-8000-0000000000e1'
  ) then
    raise exception 'ECHEC capacité retirée mais toujours active';
  end if;
  raise notice 'OK la capacité donne le droit aux membres actuels, son retrait le coupe';
end
$$;

insert into public.award_categories (id, edition_year, name) values ('00000000-0000-4000-8000-0000000000a1', 2026, 'Prix fictif');
insert into public.award_candidates (id, category_id, nominated_user_id) values
  ('00000000-0000-4000-8000-0000000000b1', '00000000-0000-4000-8000-0000000000a1', '00000000-0000-4000-8000-0000000000e2');
-- Ce que fait l'EM à chaque vote.
update public.award_candidates set votes = votes + 1 where id = '00000000-0000-4000-8000-0000000000b1';

do $$
begin
  if exists (
    select 1 from bureau.audit_log
    where table_name = 'award_candidates' and action = 'update' and row_id = '00000000-0000-4000-8000-0000000000b1'
  ) then
    raise exception 'ECHEC secret du vote : le compteur de votes est journalisé';
  end if;
  if not exists (
    select 1 from bureau.audit_log
    where table_name = 'award_categories' and row_id = '00000000-0000-4000-8000-0000000000a1' and reason = 'Raison fictive'
  ) then
    raise exception 'ECHEC création d''un prix absente du journal';
  end if;
  raise notice 'OK un prix est journalisé, un vote ne l''est jamais';
end
$$;

rollback;
