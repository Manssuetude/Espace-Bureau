-- Vérification de la migration 202612291000_taches_planifiees.sql (COM-015).
-- À lancer après la migration, en local ou en dev, avec postgres :
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202612291000_taches_planifiees_test.sql
-- Tout se passe dans une transaction annulée : aucune donnée ne reste. Données fictives.

begin;

-- Sur Supabase, postgres n'est pas superutilisateur : il lui faut l'option SET pour « set role ».
-- Annulé par le rollback final.
grant eb_api to current_user with inherit false, set true;

-- 1. RLS, droits, triggers ----------------------------------------------------------------
do $$
declare
  v text;
begin
  select string_agg(c.relname, ', ') into v
  from pg_class c
  where c.relnamespace = 'bureau'::regnamespace and c.relname in ('scheduled_runs', 'scheduled_task_runs')
    and not c.relrowsecurity;
  if v is not null then raise exception 'ECHEC RLS absente : %', v; end if;

  if not has_table_privilege('eb_api', 'bureau.scheduled_runs', 'select, insert, update')
     or not has_table_privilege('eb_api', 'bureau.scheduled_task_runs', 'select, insert, update') then
    raise exception 'ECHEC eb_api ne peut pas lire et écrire le suivi';
  end if;
  if has_table_privilege('eb_api', 'bureau.scheduled_runs', 'delete')
     or has_table_privilege('eb_api', 'bureau.scheduled_task_runs', 'delete') then
    raise exception 'ECHEC DELETE accordé sur le suivi';
  end if;

  select string_agg(r.rolname || ' -> ' || c.relname, ', ') into v
  from pg_roles r cross join pg_class c
  where r.rolname in ('anon', 'authenticated')
    and c.relnamespace = 'bureau'::regnamespace and c.relname in ('scheduled_runs', 'scheduled_task_runs')
    and has_table_privilege(r.oid, c.oid, 'select, insert, update');
  if v is not null then raise exception 'ECHEC suivi ouvert à : %', v; end if;

  if (select count(*) from pg_trigger g join pg_class c on c.oid = g.tgrelid
      where c.relnamespace = 'bureau'::regnamespace and c.relname in ('scheduled_runs', 'scheduled_task_runs')
        and g.tgname = 'audit_row') <> 2 then
    raise exception 'ECHEC trigger d''audit absent sur le suivi';
  end if;
  raise notice 'OK RLS active, eb_api en lecture et écriture sans DELETE, rien pour anon, audit posé';
end
$$;

insert into public.users (id, email, first_name, last_name, role, status)
values ('00000000-0000-4000-8000-00000000f016', 'fictif.taches@example.test', 'Fictif', 'Taches', 'member', 'active');

-- 2. Verrou du cron, lancements manuels libres, audit --------------------------------------------
set local role eb_api;
select set_config('app.name', 'eb', true), set_config('app.reason', 'Tâche planifiée', true);

do $$
declare
  v_run uuid;
  v_manual uuid;
  v_first uuid;
  v_second uuid;
  v_count integer;
begin
  insert into bureau.scheduled_runs (trigger, run_day) values ('cron', '2026-12-29') returning id into v_run;

  insert into bureau.scheduled_task_runs (run_id, task_name, run_day, trigger)
  values (v_run, 'tache_fictive', '2026-12-29', 'cron')
  on conflict (task_name, run_day) where trigger = 'cron' do nothing returning id into v_first;
  insert into bureau.scheduled_task_runs (run_id, task_name, run_day, trigger)
  values (v_run, 'tache_fictive', '2026-12-29', 'cron')
  on conflict (task_name, run_day) where trigger = 'cron' do nothing returning id into v_second;
  if v_first is null or v_second is not null then
    raise exception 'ECHEC verrou du cron : première % , seconde %', v_first, v_second;
  end if;

  -- Le lendemain, la même tâche repart.
  insert into bureau.scheduled_task_runs (run_id, task_name, run_day, trigger)
  values (v_run, 'tache_fictive', '2026-12-30', 'cron')
  on conflict (task_name, run_day) where trigger = 'cron' do nothing returning id into v_second;
  if v_second is null then raise exception 'ECHEC verrou du cron bloque le lendemain'; end if;

  -- Lancement manuel : sans verrou, avec son auteur.
  insert into bureau.scheduled_runs (trigger, run_day, requested_by)
  values ('manuel', '2026-12-29', '00000000-0000-4000-8000-00000000f016') returning id into v_manual;
  insert into bureau.scheduled_task_runs (run_id, task_name, run_day, trigger)
  values (v_manual, 'tache_fictive', '2026-12-29', 'manuel'), (v_manual, 'tache_fictive', '2026-12-29', 'manuel');

  update bureau.scheduled_task_runs set status = 'failed', error_type = 'OperationalError', finished_at = clock_timestamp()
  where id = v_first;

  select count(*) into v_count from bureau.audit_log
  where table_name in ('scheduled_runs', 'scheduled_task_runs') and app = 'eb' and reason = 'Tâche planifiée';
  if v_count < 7 then raise exception 'ECHEC audit : % lignes seulement', v_count; end if;

  begin
    delete from bureau.scheduled_task_runs where id = v_first;
    raise exception 'ECHEC DELETE accepté sur le suivi';
  exception when insufficient_privilege then null;
  end;
  raise notice 'OK verrou une fois par jour pour le cron, manuel sans verrou, audit écrit, DELETE refusé';
end
$$;

reset role;

-- 3. Contraintes ----------------------------------------------------------------------------------
do $$
begin
  begin
    insert into bureau.scheduled_runs (trigger, run_day) values ('manuel', '2026-12-29');
    raise exception 'ECHEC lancement manuel sans auteur accepté';
  exception when check_violation then null;
  end;
  begin
    insert into bureau.scheduled_runs (trigger, run_day) values ('autre', '2026-12-29');
    raise exception 'ECHEC déclencheur inconnu accepté';
  exception when check_violation then null;
  end;
  begin
    update bureau.scheduled_task_runs set error_type = 'X' where status = 'running';
    if found then raise exception 'ECHEC classe d''erreur sur une tâche non échouée acceptée'; end if;
  exception when check_violation then null;
  end;
  begin
    delete from bureau.scheduled_runs;
    raise exception 'ECHEC DELETE accepté par postgres';
  exception when others then
    if sqlerrm like 'ECHEC%' then raise; end if;
  end;
  raise notice 'OK auteur exigé en manuel, déclencheur et classe d''erreur contrôlés, suppression refusée';
end
$$;

rollback;
