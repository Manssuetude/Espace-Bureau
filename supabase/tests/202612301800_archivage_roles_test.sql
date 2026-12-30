-- Vérification de la migration 202612301800_archivage_roles.sql (EB-009).
-- À lancer après la migration, avec postgres :
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202612301800_archivage_roles_test.sql
-- Tout se passe dans une transaction annulée : aucune donnée ne reste. Données fictives.

begin;

-- Sur Supabase, postgres n'est pas superutilisateur : il lui faut l'option SET pour « set role ».
-- Annulé par le rollback final.
grant eb_api to current_user with inherit false, set true;

insert into public.users (id, email, first_name, last_name, role, status) values
  ('00000000-0000-4000-8000-000000000091', 'fictif.archive@example.test', 'Fictif', 'Archive', 'member', 'active');

set local role eb_api;
select set_config('app.name', 'eb', true),
       set_config('app.actor_user_id', '00000000-0000-4000-8000-000000000091', true),
       set_config('app.reason', 'Rôle plus utilisé (test)', true);

do $$
declare
  v_role uuid;
  v_actor constant uuid := '00000000-0000-4000-8000-000000000091';
begin
  insert into bureau.roles (code, name, created_by) values ('test_archive', 'Test archive', v_actor)
  returning id into v_role;

  -- 1. Les trois colonnes ensemble, raison non vide.
  begin
    update bureau.roles set archived_at = now() where id = v_role;
    raise exception 'ECHEC archivage sans auteur ni raison accepté';
  exception when check_violation then
    raise notice 'OK archivage sans auteur ni raison refusé';
  end;
  begin
    update bureau.roles set archived_at = now(), archived_by = v_actor, archive_reason = '  ' where id = v_role;
    raise exception 'ECHEC archivage avec une raison vide accepté';
  exception when check_violation then
    raise notice 'OK archivage avec une raison vide refusé';
  end;

  -- 2. eb_api archive ; le journal garde l'auteur et la raison.
  update bureau.roles set archived_at = now(), archived_by = v_actor, archive_reason = 'Rôle plus utilisé (test)'
  where id = v_role;
  if not exists (
    select 1 from bureau.audit_log
    where table_name = 'roles' and row_id = v_role::text and action = 'update'
      and actor_user_id = v_actor and reason = 'Rôle plus utilisé (test)'
  ) then
    raise exception 'ECHEC archivage absent du journal, ou sans auteur ni raison';
  end if;
  raise notice 'OK archivage par eb_api, tracé au journal';

  -- 3. Réactivation.
  update bureau.roles set archived_at = null, archived_by = null, archive_reason = null where id = v_role;
  raise notice 'OK réactivation';

  -- 4. Le rôle admin ne s'archive pas.
  begin
    update bureau.roles set archived_at = now(), archived_by = v_actor, archive_reason = 'Test' where code = 'admin';
    raise exception 'ECHEC rôle admin archivé';
  exception when check_violation then
    raise notice 'OK rôle admin non archivable';
  end;
end
$$;

rollback;
