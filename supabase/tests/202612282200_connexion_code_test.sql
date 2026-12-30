-- Vérification de la migration 202612282200_connexion_code.sql (EB-006).
-- À lancer après la migration, en local ou en dev, avec postgres :
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202612282200_connexion_code_test.sql
-- Tout se passe dans une transaction annulée : aucune donnée ne reste.
-- Données fictives uniquement (empreintes inventées, domaine example.test).

begin;

-- Sur Supabase, postgres n'est pas superutilisateur : il lui faut l'option SET pour « set role ».
-- Annulé par le rollback final.
grant eb_api to current_user with inherit false, set true;

-- 1. RLS, droits d'eb_api, pas d'audit ------------------------------------------------
do $$
declare
  v text;
begin
  select string_agg(c.relname, ', ') into v
  from pg_class c
  where c.relnamespace = 'bureau'::regnamespace and c.relname in ('login_codes', 'login_sessions')
    and not c.relrowsecurity;
  if v is not null then raise exception 'ECHEC RLS absente : %', v; end if;

  if not has_table_privilege('eb_api', 'bureau.login_codes', 'select, insert, update')
     or not has_table_privilege('eb_api', 'bureau.login_sessions', 'select, insert, update') then
    raise exception 'ECHEC eb_api ne peut pas lire et écrire les codes et les sessions';
  end if;
  if has_table_privilege('eb_api', 'bureau.login_codes', 'delete')
     or has_table_privilege('eb_api', 'bureau.login_sessions', 'delete')
     or has_table_privilege('eb_api', 'bureau.login_codes', 'truncate')
     or has_table_privilege('eb_api', 'bureau.login_sessions', 'truncate') then
    raise exception 'ECHEC DELETE ou TRUNCATE accordé sur les codes ou les sessions';
  end if;
  -- anon et authenticated n'existent que sur Supabase.
  select string_agg(r.rolname || ' -> ' || c.relname, ', ') into v
  from pg_roles r cross join pg_class c
  where r.rolname in ('anon', 'authenticated')
    and c.relnamespace = 'bureau'::regnamespace and c.relname in ('login_codes', 'login_sessions')
    and has_table_privilege(r.oid, c.oid, 'select, insert, update');
  if v is not null then raise exception 'ECHEC codes ou sessions ouverts à : %', v; end if;
  if exists (
    select 1 from pg_trigger g join pg_class c on c.oid = g.tgrelid
    where c.relnamespace = 'bureau'::regnamespace and c.relname in ('login_codes', 'login_sessions')
      and g.tgname = 'audit_row'
  ) then
    raise exception 'ECHEC trigger d''audit posé sur les codes ou les sessions (décision 0015)';
  end if;
  raise notice 'OK RLS active, eb_api en lecture et écriture sans DELETE, rien pour anon, pas d''audit';
end
$$;

-- Fiche fictive pour la clé étrangère des sessions.
insert into public.users (id, email, first_name, last_name, role, status)
values ('00000000-0000-4000-8000-00000000e601', 'fictif.connexion@example.test', 'Fictif', 'Connexion', 'member', 'active');

-- 2. Écriture par eb_api, puis refus de suppression ------------------------------------
set local role eb_api;

insert into bureau.login_codes (email_hash, code_hash, created_at, expires_at)
values ('empreinte-adresse-fictive', 'empreinte-code-fictive', now(), now() + interval '10 minutes');
update bureau.login_codes set attempts = attempts + 1 where email_hash = 'empreinte-adresse-fictive';
insert into bureau.login_sessions (token_hash, user_id, created_at, last_seen_at, expires_at)
values ('empreinte-jeton-fictive', '00000000-0000-4000-8000-00000000e601', now(), now(), now() + interval '7 days');
update bureau.login_sessions set revoked_at = now() where token_hash = 'empreinte-jeton-fictive';

do $$
begin
  begin
    delete from bureau.login_codes where email_hash = 'empreinte-adresse-fictive';
    raise exception 'ECHEC DELETE accepté sur bureau.login_codes';
  exception when insufficient_privilege then null;
  end;
  begin
    delete from bureau.login_sessions where token_hash = 'empreinte-jeton-fictive';
    raise exception 'ECHEC DELETE accepté sur bureau.login_sessions';
  exception when insufficient_privilege then null;
  end;
  raise notice 'OK eb_api écrit codes et sessions, et ne peut pas les supprimer';
end
$$;

reset role;

-- 3. Même postgres ne supprime pas (trigger), et les contraintes tiennent --------------------
do $$
begin
  begin
    delete from bureau.login_sessions where token_hash = 'empreinte-jeton-fictive';
    raise exception 'ECHEC DELETE accepté par postgres sur bureau.login_sessions';
  exception when others then
    if sqlerrm like 'ECHEC%' then raise; end if;
  end;
  begin
    insert into bureau.login_codes (email_hash, code_hash, created_at, expires_at)
    values ('empreinte-x', 'empreinte-y', now(), now() - interval '1 minute');
    raise exception 'ECHEC code expiré avant sa création accepté';
  exception when check_violation then null;
  end;
  begin
    update bureau.login_codes set attempts = -1 where email_hash = 'empreinte-adresse-fictive';
    raise exception 'ECHEC nombre d''essais négatif accepté';
  exception when check_violation then null;
  end;
  begin
    insert into bureau.login_sessions (token_hash, user_id, created_at, expires_at)
    values ('empreinte-jeton-fictive', '00000000-0000-4000-8000-00000000e601', now(), now() + interval '1 day');
    raise exception 'ECHEC deux sessions avec la même empreinte acceptées';
  exception when unique_violation then null;
  end;
  raise notice 'OK suppression refusée même à postgres, contraintes de durée, d''essais et d''unicité';
end
$$;

rollback;
