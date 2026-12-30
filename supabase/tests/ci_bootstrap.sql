-- Amorçage de la base jetable des tests SQL (EB-109).
-- Crée seulement ce que Supabase fournit d'habitude et que les migrations ou les tests supposent.
-- eb_api et em_api n'y sont pas : ce sont les migrations qui les créent.
--
-- Lancé par run_sql_tests.sh, sur une base vide, avec le superutilisateur supabase_admin et la
-- variable psql postgres_password. Jamais sur une base Supabase : tout y existe déjà.

\set ON_ERROR_STOP on

begin;

-- 1. Rôles. Comme sur Supabase, postgres n'est PAS superutilisateur : un test qui ne passe qu'avec
--    un superutilisateur échouerait en dev.
create role postgres with login createrole createdb bypassrls replication password :'postgres_password';
create role anon nologin;
create role authenticated nologin;
create role service_role nologin bypassrls;

-- 2. postgres possède la base et le schéma public ; schéma des extensions.
select format('alter database %I owner to postgres', current_database()) \gexec
select format('alter database %I set search_path to "$user", public, extensions', current_database()) \gexec
alter schema public owner to postgres;
create schema extensions authorization postgres;
grant usage on schema public, extensions to anon, authenticated, service_role;

-- 3. Droits par défaut de Supabase : toute table créée dans public par postgres est ouverte aux
--    rôles de l'API de données. La RLS et les revoke des migrations doivent faire avec.
alter default privileges for role postgres in schema public
  grant all on tables to anon, authenticated, service_role;
alter default privileges for role postgres in schema public
  grant all on sequences to anon, authenticated, service_role;
alter default privileges for role postgres in schema public
  grant all on functions to anon, authenticated, service_role;

commit;
