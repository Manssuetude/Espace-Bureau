-- Vérification de la migration 202612312345_deux_responsables.sql (EB-116).
-- À lancer après la migration, avec postgres :
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202612312345_deux_responsables_test.sql
-- Lecture seule. Les refus de la base (troisième responsable, deuxième vice) sont testés dans
-- api/tests/test_responsables_db.py.

begin;

do $$
declare
  v text;
begin
  select string_agg(view_schema || '.' || view_name, ', ') into v
  from information_schema.view_column_usage
  where table_schema = 'public' and table_name = 'commissions' and column_name = 'leader_id';
  if v is not null then
    raise exception 'ECHEC leader_id encore lu par : %', v;
  end if;
  raise notice 'OK aucune vue ne lit commissions.leader_id';

  if pg_get_viewdef('bureau.v_effective_rights'::regclass) not like '%manage_session_plan%' then
    raise exception 'ECHEC la capacité manage_session_plan (COM-016) a disparu de la vue';
  end if;
  raise notice 'OK les deux capacités restent dans la vue';

  if not has_table_privilege('eb_api', 'bureau.v_effective_rights', 'select') then
    raise exception 'ECHEC eb_api ne lit plus les droits';
  end if;
  raise notice 'OK eb_api lit les droits';
end
$$;

rollback;
