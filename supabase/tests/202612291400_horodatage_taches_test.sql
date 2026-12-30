-- Vérification de la migration 202612291400_horodatage_taches.sql (COM-015).
-- À lancer après la migration, en local ou en dev, avec postgres :
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202612291400_horodatage_taches_test.sql
-- Tout se passe dans une transaction annulée : aucune donnée ne reste. Données fictives.

begin;

-- Sur Supabase, postgres n'est pas superutilisateur : il lui faut l'option SET pour « set role ».
-- Annulé par le rollback final.
grant eb_api to current_user with inherit false, set true;

set local role eb_api;
select set_config('app.name', 'eb', true), set_config('app.reason', 'Tâche planifiée', true);

-- Tout dans une seule transaction, là où now() ne bouge pas : la durée doit rester juste.
do $$
declare
  v_run uuid;
  v_task uuid;
  v_run_duration interval;
  v_task_duration interval;
begin
  insert into bureau.scheduled_runs (trigger, run_day) values ('cron', '2026-12-29') returning id into v_run;
  insert into bureau.scheduled_task_runs (run_id, task_name, run_day, trigger)
  values (v_run, 'tache_fictive', '2026-12-29', 'cron') returning id into v_task;
  perform pg_sleep(0.05);
  -- Mêmes requêtes que l'API (ScheduleRepository).
  update bureau.scheduled_task_runs set status = 'succeeded', finished_at = clock_timestamp() where id = v_task;
  update bureau.scheduled_runs set finished_at = clock_timestamp() where id = v_run;

  select finished_at - started_at into v_task_duration from bureau.scheduled_task_runs where id = v_task;
  select finished_at - started_at into v_run_duration from bureau.scheduled_runs where id = v_run;
  if v_task_duration < interval '40 milliseconds' or v_run_duration < interval '40 milliseconds' then
    raise exception 'ECHEC durées fausses : tâche %, passage %', v_task_duration, v_run_duration;
  end if;
  if (select started_at from bureau.scheduled_runs where id = v_run) = now() then
    raise exception 'ECHEC started_at vaut encore now()';
  end if;
  raise notice 'OK début et fin à l''instant réel : tâche %, passage %', v_task_duration, v_run_duration;
end
$$;

rollback;
