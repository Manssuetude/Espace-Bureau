-- Vérification de la migration 202612312300_salles_suppression_archivage.sql (EB-030).
-- À lancer après la migration, avec postgres :
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202612312300_salles_suppression_archivage_test.sql
-- Tout se passe dans une transaction annulée : aucune donnée ne reste. Données fictives.
-- L'absence de DELETE sur toute autre table de public est vérifiée par 202612312200_eb_api_retrait_presence_test.sql.

begin;

grant eb_api to current_user with inherit false, set true;

do $$
begin
  if not has_table_privilege('eb_api', 'public.locations', 'delete') then
    raise exception 'ECHEC eb_api ne supprime pas une salle';
  end if;
  if has_table_privilege('eb_api', 'bureau.location_archives', 'delete') then
    raise exception 'ECHEC eb_api supprime un archivage';
  end if;
  if has_table_privilege('em_api', 'bureau.location_archives', 'select, insert, update, delete') then
    raise exception 'ECHEC em_api a un droit sur bureau.location_archives';
  end if;
  if not (select relrowsecurity from pg_class where oid = 'bureau.location_archives'::regclass) then
    raise exception 'ECHEC RLS absente';
  end if;
  raise notice 'OK droits sur les salles et leurs archives';
end
$$;

insert into public.users (id, email, first_name, last_name, role, status) values
  ('00000000-0000-4000-8000-0000000000e1', 'fictif.salles@example.test', 'Fictif', 'Salles', 'member', 'active');

set local role eb_api;
select set_config('app.name', 'eb', true),
       set_config('app.actor_user_id', '00000000-0000-4000-8000-0000000000e1', true),
       set_config('app.reason', 'Raison fictive', true);

do $$
declare
  v_actor constant uuid := '00000000-0000-4000-8000-0000000000e1';
  v_id uuid;
begin
  insert into public.locations (id, name, address) values (gen_random_uuid(), 'Salle fictive', '1 rue Fictive')
  returning id into v_id;
  begin
    insert into bureau.location_archives (location_id, archived_at) values (v_id, now());
    raise exception 'ECHEC archivage sans auteur accepté';
  exception when not_null_violation then null;
  end;
  insert into bureau.location_archives (location_id, archived_at, changed_by) values (v_id, now(), v_actor);
  update bureau.location_archives set archived_at = null where location_id = v_id;
  delete from public.locations where id = v_id;
  if exists (select 1 from bureau.location_archives where location_id = v_id) then
    raise exception 'ECHEC l''archivage reste après la suppression de la salle';
  end if;
  if (
    select array_agg(table_name || ' ' || action order by id) from bureau.audit_log
    where row_id = v_id::text and actor_user_id = v_actor and reason = 'Raison fictive'
  ) is distinct from array[
    'locations insert', 'location_archives insert', 'location_archives update',
    'locations delete', 'location_archives delete'
  ] then
    raise exception 'ECHEC journal incomplet : %', (
      select array_agg(table_name || ' ' || action order by id) from bureau.audit_log where row_id = v_id::text);
  end if;
  raise notice 'OK archiver, remettre en service et supprimer sont tracés avec l''auteur et la raison';
end
$$;
reset role;

rollback;
