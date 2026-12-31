-- Vérification de la migration 202612281200_role_eb_api.sql.
-- À lancer après la migration, en local ou en dev, avec postgres :
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202612281200_role_eb_api_test.sql
-- Tout se passe dans une transaction annulée : aucune donnée ne reste.
-- Données fictives uniquement (domaine example.test).

begin;

-- Sur Supabase, postgres n'est pas superutilisateur : il lui faut l'option SET pour « set role ».
-- Annulé par le rollback final.
grant eb_api to current_user with inherit false, set true;

-- 1. Attributs du rôle ----------------------------------------------------------
do $$
declare
  r record;
begin
  select * into r from pg_roles where rolname = 'eb_api';
  if not found then raise exception 'ECHEC rôle eb_api absent'; end if;
  if not r.rolcanlogin or not r.rolbypassrls or r.rolsuper or r.rolcreaterole or r.rolcreatedb then
    raise exception 'ECHEC attributs eb_api : login %, bypassrls %, super %, createrole %, createdb %',
      r.rolcanlogin, r.rolbypassrls, r.rolsuper, r.rolcreaterole, r.rolcreatedb;
  end if;
  raise notice 'OK eb_api : login, bypassrls, ni superutilisateur ni createrole ni createdb';
end
$$;

-- 2. Couverture des droits ------------------------------------------------------
do $$
declare
  v text;
begin
  -- Toute table bureau et tresorerie est lisible.
  select string_agg(n.nspname || '.' || c.relname, ', ') into v
  from pg_class c join pg_namespace n on n.oid = c.relnamespace
  where n.nspname in ('bureau', 'tresorerie') and c.relkind in ('r', 'v')
    and not has_table_privilege('eb_api', c.oid, 'select');
  if v is not null then raise exception 'ECHEC sans SELECT : %', v; end if;

  -- Aucun TRUNCATE nulle part ; DELETE seulement sur les appareils abonnés (EB-016) et les présences (EB-029).
  select string_agg(n.nspname || '.' || c.relname, ', ') into v
  from pg_class c join pg_namespace n on n.oid = c.relnamespace
  where n.nspname in ('bureau', 'tresorerie', 'public') and c.relkind = 'r'
    and ((has_table_privilege('eb_api', c.oid, 'delete') and c.oid not in ('public.push_subscriptions'::regclass, 'public.session_attendances'::regclass, 'public.locations'::regclass)) or has_table_privilege('eb_api', c.oid, 'truncate'));
  if v is not null then raise exception 'ECHEC DELETE ou TRUNCATE accordé : %', v; end if;

  -- Rien sur les tables propres à l'EM.
  select string_agg(c.relname, ', ') into v
  from pg_class c
  where c.relnamespace = 'public'::regnamespace
    and c.relname in ('otps', 'books', 'book_requests', 'book_loans', 'book_wishlist_items',
                      'book_notifications', 'calendar_feeds', 'alembic_version')
    and has_table_privilege('eb_api', c.oid, 'select, insert, update');
  if v is not null then raise exception 'ECHEC droit sur une table propre à l''EM : %', v; end if;

  -- Le journal d'audit est en lecture seule pour eb_api.
  if has_table_privilege('eb_api', 'bureau.audit_log', 'insert, update') then
    raise exception 'ECHEC eb_api peut écrire dans bureau.audit_log';
  end if;
  raise notice 'OK droits : tout bureau et tresorerie lisible, DELETE sur les appareils et les présences seulement, rien sur les tables EM, audit en lecture';
end
$$;

-- Données fictives posées par postgres, pour vérifier que eb_api les voit malgré la RLS.
insert into public.users (id, email, first_name, last_name, role, status) values
  ('00000000-0000-4000-8000-000000000001', 'bureau@example.test', 'Alice', 'Test', 'member', 'active');
insert into public.commissions (id, name, kind) values
  ('00000000-0000-4000-8000-0000000000c1', 'Commission (test eb_api)', 'commission');
insert into public.commission_members (id, commission_id, user_id, role) values
  ('00000000-0000-4000-8000-0000000000d1', '00000000-0000-4000-8000-0000000000c1', '00000000-0000-4000-8000-000000000001', 'member');

-- Le contrôle « malgré la RLS » n'a de sens que si la RLS est active sur la table lue.
do $$
begin
  if not (select relrowsecurity from pg_class where oid = 'public.commission_members'::regclass) then
    raise exception 'ECHEC prérequis : RLS inactive sur public.commission_members';
  end if;
end
$$;

set local role eb_api;
select set_config('app.actor_user_id', '00000000-0000-4000-8000-000000000001', true);
select set_config('app.name', 'eb', true);

-- 3. Requêtes de la route de santé ------------------------------------------------
do $$
begin
  perform 1 from bureau.settings limit 1;
  perform 1 from tresorerie.exercice limit 1;
  raise notice 'OK requêtes de /health en tant que eb_api';
end
$$;

-- 4. Lecture malgré la RLS de public, écriture, audit ------------------------------
do $$
begin
  if (select count(*) from public.commission_members
      where commission_id = '00000000-0000-4000-8000-0000000000c1') <> 1 then
    raise exception 'ECHEC eb_api ne voit pas public.commission_members (RLS active, sans règle)';
  end if;
  insert into tresorerie.exercice (annee) values (2099);
  insert into tresorerie.compte_tresorerie (type, libelle) values ('stripe', 'Stripe (test eb_api)');
  perform set_config('app.reason', 'Correction (test eb_api)', true);
  update tresorerie.compte_tresorerie set libelle = 'Stripe modifié (test eb_api)' where libelle = 'Stripe (test eb_api)';
  update public.users set status = 'suspended' where email = 'bureau@example.test';
  if (select count(*) from bureau.audit_log
      where actor_user_id = '00000000-0000-4000-8000-000000000001' and app = 'eb') < 4 then
    raise exception 'ECHEC audit non écrit pour eb_api';
  end if;
  perform 1 from tresorerie.v_situation_membre limit 1;
  perform 1 from bureau.v_effective_rights limit 1;
  perform 1 from public.active_members limit 1;
  raise notice 'OK lecture malgré la RLS, écriture, audit écrit par trigger, vues lisibles';
end
$$;

-- 5. Refus ---------------------------------------------------------------------
do $$
begin
  begin
    delete from bureau.tasks;
    raise exception 'ECHEC DELETE accepté';
  exception when insufficient_privilege then null;
  end;
  begin
    perform 1 from public.otps limit 1;
    raise exception 'ECHEC lecture de public.otps acceptée';
  exception when insufficient_privilege then null;
  end;
  begin
    insert into bureau.audit_log (action, schema_name, table_name) values ('insert', 'x', 'y');
    raise exception 'ECHEC écriture directe dans audit_log acceptée';
  exception when insufficient_privilege then null;
  end;
  begin
    create table public.eb_api_test (id int);
    raise exception 'ECHEC création de table dans public acceptée';
  exception when insufficient_privilege then null;
  end;
  raise notice 'OK refus : DELETE, public.otps, écriture directe du journal, création de table';
end
$$;

rollback;
