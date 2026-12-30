-- Vérification de la migration 202612282000_eb_api_retrait_plan_seance.sql.
-- À lancer après la migration, en local ou en dev, avec postgres :
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202612282000_eb_api_retrait_plan_seance_test.sql
-- Tout se passe dans une transaction annulée : aucune donnée ne reste.

begin;

-- Sur Supabase, postgres n'est pas superutilisateur : il lui faut l'option SET pour « set role ».
-- Annulé par le rollback final.
grant eb_api to current_user with inherit false, set true;

-- 1. Droits : lecture gardée, plus d'écriture --------------------------------------
do $$
declare
  v text;
begin
  select string_agg(c.relname, ', ') into v
  from pg_class c
  where c.relnamespace = 'public'::regnamespace
    and c.relname in ('activity_templates', 'session_objectives', 'work_groups', 'work_group_members')
    and (has_table_privilege('eb_api', c.oid, 'insert') or has_table_privilege('eb_api', c.oid, 'update'));
  if v is not null then raise exception 'ECHEC eb_api écrit encore : %', v; end if;

  select string_agg(c.relname, ', ') into v
  from pg_class c
  where c.relnamespace = 'public'::regnamespace
    and c.relname in ('activity_templates', 'session_objectives', 'work_groups', 'work_group_members')
    and not has_table_privilege('eb_api', c.oid, 'select');
  if v is not null then raise exception 'ECHEC eb_api ne lit plus : %', v; end if;

  if (select count(*) from pg_class
      where relnamespace = 'public'::regnamespace
        and relname in ('activity_templates', 'session_objectives', 'work_groups', 'work_group_members')) <> 4 then
    raise exception 'ECHEC prérequis : une des 4 tables manque dans public';
  end if;

  -- Les autres tables écrites par l'EB gardent leurs droits (exemple : sessions).
  if not has_table_privilege('eb_api', 'public.sessions', 'insert, update') then
    raise exception 'ECHEC eb_api a perdu l''écriture sur public.sessions';
  end if;
  raise notice 'OK droits : 4 tables en lecture seule pour eb_api, public.sessions inchangée';
end
$$;

-- 2. Refus réel en tant que eb_api ---------------------------------------------------
set local role eb_api;
do $$
begin
  perform 1 from public.work_groups limit 1;
  perform 1 from public.work_group_members limit 1;
  perform 1 from public.session_objectives limit 1;
  perform 1 from public.activity_templates limit 1;
  begin
    update public.work_groups set id = id where false;
    raise exception 'ECHEC UPDATE de public.work_groups accepté';
  exception when insufficient_privilege then null;
  end;
  begin
    update public.activity_templates set id = id where false;
    raise exception 'ECHEC UPDATE de public.activity_templates accepté';
  exception when insufficient_privilege then null;
  end;
  raise notice 'OK eb_api lit les 4 tables et ne peut plus les modifier';
end
$$;

rollback;
