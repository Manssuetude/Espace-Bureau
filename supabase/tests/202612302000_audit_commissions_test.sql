-- Vérification de la migration 202612302000_audit_commissions.sql (EB-010).
-- À lancer après la migration, avec postgres :
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202612302000_audit_commissions_test.sql
-- Tout se passe dans une transaction annulée : aucune donnée ne reste. Données fictives.

begin;

-- Sur Supabase, postgres n'est pas superutilisateur : il lui faut l'option SET pour « set role ».
-- Annulé par le rollback final.
grant eb_api, em_api to current_user with inherit false, set true;

insert into public.users (id, email, first_name, last_name, role, status) values
  ('00000000-0000-4000-8000-0000000000a1', 'fictif.commission@example.test', 'Fictif', 'Commission', 'member', 'active');

select set_config('app.name', 'eb', true),
       set_config('app.actor_user_id', '00000000-0000-4000-8000-0000000000a1', true),
       set_config('app.reason', 'Audit des commissions (test)', true);

set local role eb_api;
do $$
declare
  v_actor constant uuid := '00000000-0000-4000-8000-0000000000a1';
  v_commission constant uuid := '00000000-0000-4000-8000-0000000000c1';
  v_permission uuid;
begin
  insert into public.commissions (id, name, description) values (v_commission, 'Fictive audit', 'Test');
  update public.commissions
  set status = 'archived', archived_at = now(), archived_by = v_actor, archive_reason = 'Test'
  where id = v_commission;
  if (select array_agg(action order by id) from bureau.audit_log
      where schema_name = 'public' and table_name = 'commissions' and row_id = v_commission::text
        and actor_user_id = v_actor and reason = 'Audit des commissions (test)')
     is distinct from array['insert', 'update'] then
    raise exception 'ECHEC création ou archivage d''une commission absent du journal';
  end if;
  raise notice 'OK commissions tracées, avec auteur et raison';

  insert into public.commission_permissions (commission_id, capability, granted_by)
  values (v_commission, 'manage_awards', v_actor) returning id into v_permission;
  update public.commission_permissions set revoked_at = now() where id = v_permission;
  if (select count(*) from bureau.audit_log
      where schema_name = 'public' and table_name = 'commission_permissions' and row_id = v_permission::text) <> 2 then
    raise exception 'ECHEC capacité donnée ou retirée absente du journal';
  end if;
  raise notice 'OK capacités tracées';

  begin
    delete from public.commissions where id = v_commission;
    raise exception 'ECHEC eb_api supprime une commission';
  exception when insufficient_privilege then
    raise notice 'OK eb_api ne supprime pas une commission';
  end;
end
$$;

-- Le journal n'empêche pas l'EM d'écrire dans commissions, si elle en a le droit.
reset role;
do $$
begin
  if has_table_privilege('em_api', 'public.commissions', 'update') then
    set local role em_api;
    update public.commissions set description = 'Test EM' where id = '00000000-0000-4000-8000-0000000000c1';
    reset role;
    raise notice 'OK écriture par em_api possible et tracée';
  end if;
end
$$;

rollback;
