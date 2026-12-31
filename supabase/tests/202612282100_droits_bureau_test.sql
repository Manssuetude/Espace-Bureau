-- Vérification de la migration 202612282100_droits_bureau.sql.
-- À lancer après la migration, avec postgres :
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202612282100_droits_bureau_test.sql
-- Tout se passe dans une transaction annulée : aucune donnée ne reste.
-- Données fictives uniquement (personnes « Fictif », adresses fictif.*).

begin;

select set_config('app.name', 'eb', true);
select set_config('app.reason', 'Test EB-007', true);

-- Personnes fictives -------------------------------------------------------------
-- a : responsable Intégration + trésorier + droit ponctuel (cumul) ; b : droit ponctuel expiré ;
-- c : responsable de la commission X ; d : suspendu avec un rôle ; e : sans rôle ;
-- f : compte désactivé ; g : leader de X sans attribution ; h : admin ; i : droit révoqué.
insert into public.users (id, email, first_name, last_name, role, status) values
  ('00000000-0000-4000-8000-00000000000a', 'fictif.a@example.test', 'Fictif', 'A', 'member', 'active'),
  ('00000000-0000-4000-8000-00000000000b', 'fictif.b@example.test', 'Fictif', 'B', 'member', 'active'),
  ('00000000-0000-4000-8000-00000000000c', 'fictif.c@example.test', 'Fictif', 'C', 'member', 'active'),
  ('00000000-0000-4000-8000-00000000000d', 'fictif.d@example.test', 'Fictif', 'D', 'member', 'suspended'),
  ('00000000-0000-4000-8000-00000000000e', 'fictif.e@example.test', 'Fictif', 'E', 'member', 'active'),
  ('00000000-0000-4000-8000-00000000000f', 'fictif.f@example.test', 'Fictif', 'F', 'member', 'active'),
  ('00000000-0000-4000-8000-000000000010', 'fictif.g@example.test', 'Fictif', 'G', 'member', 'active'),
  ('00000000-0000-4000-8000-000000000011', 'fictif.h@example.test', 'Fictif', 'H', 'member', 'active'),
  ('00000000-0000-4000-8000-000000000012', 'fictif.i@example.test', 'Fictif', 'I', 'member', 'active');
select set_config('app.actor_user_id', '00000000-0000-4000-8000-000000000011', true);

insert into bureau.google_accounts (user_id, workspace_email, is_active)
select u.id, replace(u.email, '@example.test', '@manssuetude.com'), u.email <> 'fictif.f@example.test'
from public.users u where u.email like 'fictif.%@example.test';

insert into public.commissions (id, name, kind) values
  ('00000000-0000-4000-8000-0000000000c1', 'Commission X (test EB-007)', 'commission'),
  ('00000000-0000-4000-8000-0000000000c2', 'Commission Y (test EB-007)', 'commission');

create temporary table t_role on commit drop as select code, id from bureau.roles;

insert into bureau.role_assignments (role_id, user_id, commission_id, assigned_by, reason)
select (select id from t_role where code = x.code), x.user_id::uuid, x.commission_id::uuid,
       '00000000-0000-4000-8000-000000000011', 'Test EB-007'
from (values
  ('responsable_integration', '00000000-0000-4000-8000-00000000000a', null),
  ('tresorier', '00000000-0000-4000-8000-00000000000a', null),
  ('responsable_commission', '00000000-0000-4000-8000-00000000000c', '00000000-0000-4000-8000-0000000000c1'),
  ('president', '00000000-0000-4000-8000-00000000000d', null),
  ('secretaire', '00000000-0000-4000-8000-00000000000f', null),
  ('admin', '00000000-0000-4000-8000-000000000011', null)
) as x (code, user_id, commission_id);

insert into bureau.one_off_rights (user_id, module, part, level, reason, granted_by, starts_at, expires_at) values
  ('00000000-0000-4000-8000-00000000000a', 'tresorerie', 'operations', 'read', 'Test cumul', '00000000-0000-4000-8000-000000000011', now() - interval '1 day', null),
  ('00000000-0000-4000-8000-00000000000a', 'seances', 'noter_seances', 'write', 'Test droit spécial', '00000000-0000-4000-8000-000000000011', now() - interval '1 day', null),
  ('00000000-0000-4000-8000-00000000000b', 'seances', 'seances', 'write', 'Test expiré', '00000000-0000-4000-8000-000000000011', now() - interval '10 days', now() - interval '1 day'),
  ('00000000-0000-4000-8000-000000000012', 'secretariat', 'membres', 'write', 'Test révoqué', '00000000-0000-4000-8000-000000000011', now() - interval '10 days', null);
update bureau.one_off_rights
set revoked_at = now() - interval '1 minute', revoked_by = '00000000-0000-4000-8000-000000000011', revoke_reason = 'Fin de mission (test)'
where user_id = '00000000-0000-4000-8000-000000000012';

-- 1. Rôles par défaut ----------------------------------------------------------------
do $$
begin
  if (select count(*) from bureau.roles where code in ('admin', 'president', 'vice_president', 'secretaire', 'tresorier', 'responsable_integration', 'responsable_commission')) <> 7 then
    raise exception 'ECHEC les 7 rôles par défaut ne sont pas tous là';
  end if;
  if not (select is_admin from bureau.roles where code = 'admin') or exists (select 1 from bureau.roles where is_admin and code <> 'admin') then
    raise exception 'ECHEC seul le rôle admin passe partout';
  end if;
  if (select scope from bureau.roles where code = 'responsable_commission') <> 'commission' then
    raise exception 'ECHEC responsable de commission sans portée commission';
  end if;
  if exists (select 1 from bureau.role_assignments ra join bureau.roles r on r.id = ra.role_id
             where ra.user_id not in (select id from public.users where email like 'fictif.%')) then
    raise exception 'ECHEC la migration a attribué un rôle à une personne';
  end if;
  raise notice 'OK 7 rôles par défaut, seul admin passe partout, aucune personne attribuée par la migration';
end
$$;

-- 2. Cumul et priorité du plus élevé ------------------------------------------------------
do $$
declare
  v text;
begin
  select level into v from bureau.v_effective_rights
  where user_id = '00000000-0000-4000-8000-00000000000a' and module = 'tresorerie' and part = 'operations' and commission_id is null;
  if v is distinct from 'write' then raise exception 'ECHEC cumul : tresorerie.operations = % (attendu write)', v; end if;
  select level into v from bureau.v_effective_rights
  where user_id = '00000000-0000-4000-8000-00000000000a' and module = 'integration' and part = 'invitations';
  if v is distinct from 'write' then raise exception 'ECHEC responsable Intégration : invitations = %', v; end if;
  select level into v from bureau.v_effective_rights
  where user_id = '00000000-0000-4000-8000-00000000000a' and module = 'seances' and part = 'noter_seances';
  if v is distinct from 'write' then raise exception 'ECHEC droit spécial ponctuel : %', v; end if;
  if (select count(*) from bureau.v_effective_rights
      where user_id = '00000000-0000-4000-8000-00000000000a' and module = 'tresorerie' and part = 'operations') <> 1 then
    raise exception 'ECHEC une seule ligne par partie et portée';
  end if;
  raise notice 'OK cumul des rôles et du droit ponctuel, le plus élevé l''emporte, droit spécial ponctuel';
end
$$;

-- 3. Droits ponctuels expirés ou révoqués, rôles retirés ---------------------------------------
do $$
begin
  if exists (select 1 from bureau.v_effective_rights where user_id = '00000000-0000-4000-8000-00000000000b') then
    raise exception 'ECHEC droit ponctuel expiré encore effectif';
  end if;
  if exists (select 1 from bureau.v_effective_rights where user_id = '00000000-0000-4000-8000-000000000012') then
    raise exception 'ECHEC droit ponctuel révoqué encore effectif';
  end if;
  update bureau.role_assignments
  set ended_at = now() - interval '1 second', ended_by = '00000000-0000-4000-8000-000000000011', end_reason = 'Fin de mandat (test)'
  where user_id = '00000000-0000-4000-8000-00000000000a' and role_id = (select id from t_role where code = 'tresorier');
  if exists (select 1 from bureau.v_effective_rights
             where user_id = '00000000-0000-4000-8000-00000000000a' and module = 'tresorerie' and part = 'budget') then
    raise exception 'ECHEC rôle retiré encore effectif';
  end if;
  if (select level from bureau.v_effective_rights
      where user_id = '00000000-0000-4000-8000-00000000000a' and module = 'tresorerie' and part = 'operations') <> 'read' then
    raise exception 'ECHEC après retrait du trésorier, seul le droit ponctuel (lecture) doit rester';
  end if;
  begin
    update bureau.role_assignments set ended_at = now(), ended_by = null, end_reason = null
    where user_id = '00000000-0000-4000-8000-00000000000c';
    raise exception 'ECHEC retrait sans auteur ni raison accepté';
  exception when check_violation then null;
  end;
  raise notice 'OK droit expiré, droit révoqué et rôle retiré ne comptent plus ; retrait sans raison refusé';
end
$$;

-- 4. Portée commission ------------------------------------------------------------------------
do $$
begin
  if (select commission_id from bureau.v_effective_rights
      where user_id = '00000000-0000-4000-8000-00000000000c' and module = 'seances' and part = 'ma_commission')
     is distinct from '00000000-0000-4000-8000-0000000000c1'::uuid then
    raise exception 'ECHEC ma_commission doit être limitée à la commission X';
  end if;
  if exists (select 1 from bureau.v_effective_rights
             where user_id = '00000000-0000-4000-8000-00000000000c' and module = 'seances' and part = 'ma_commission'
               and (commission_id is null or commission_id = '00000000-0000-4000-8000-0000000000c2')) then
    raise exception 'ECHEC le responsable de X a un droit sur une autre commission';
  end if;
  if (select commission_id from bureau.v_effective_rights
      where user_id = '00000000-0000-4000-8000-00000000000c' and module = 'seances' and part = 'seances') is not null then
    raise exception 'ECHEC la lecture de base du responsable doit valoir partout';
  end if;
  begin
    insert into bureau.role_assignments (role_id, user_id, assigned_by)
    values ((select id from t_role where code = 'responsable_commission'), '00000000-0000-4000-8000-00000000000e', '00000000-0000-4000-8000-000000000011');
    raise exception 'ECHEC responsable de commission sans commission accepté';
  exception when raise_exception then
    if sqlerrm <> 'commission_obligatoire' then raise; end if;
  end;
  begin
    insert into bureau.role_assignments (role_id, user_id, commission_id, assigned_by)
    values ((select id from t_role where code = 'tresorier'), '00000000-0000-4000-8000-00000000000e', '00000000-0000-4000-8000-0000000000c1', '00000000-0000-4000-8000-000000000011');
    raise exception 'ECHEC rôle global attribué pour une commission';
  exception when raise_exception then
    if sqlerrm <> 'commission_interdite' then raise; end if;
  end;
  begin
    insert into bureau.one_off_rights (user_id, module, part, level, reason, granted_by, commission_id)
    values ('00000000-0000-4000-8000-00000000000e', 'tresorerie', 'budget', 'read', 'Test', '00000000-0000-4000-8000-000000000011', '00000000-0000-4000-8000-0000000000c1');
    raise exception 'ECHEC droit ponctuel limité à une commission sur une partie non limitable';
  exception when raise_exception then
    if sqlerrm <> 'commission_interdite' then raise; end if;
  end;
  begin
    insert into bureau.one_off_rights (user_id, module, part, level, reason, granted_by)
    values ('00000000-0000-4000-8000-00000000000e', 'tresorerie', 'inconnue', 'read', 'Test', '00000000-0000-4000-8000-000000000011');
    raise exception 'ECHEC partie hors liste acceptée';
  exception when foreign_key_violation then null;
  end;
  raise notice 'OK portée commission : droits limités à X, lecture de base partout, attributions incohérentes refusées';
end
$$;

-- 5. Accès à l'EB ---------------------------------------------------------------------------
do $$
declare
  r record;
begin
  for r in
    select u.email, a.has_access, a.refusal, a.is_admin
    from bureau.v_bureau_access a join public.users u on u.id = a.user_id
    where u.email like 'fictif.%@example.test'
  loop
    if (r.email, r.has_access, coalesce(r.refusal, '-'), r.is_admin) not in (
      ('fictif.a@example.test', true, '-', false),
      ('fictif.b@example.test', false, 'aucun_role', false),
      ('fictif.c@example.test', true, '-', false),
      ('fictif.d@example.test', false, 'membre_suspendu', false),
      ('fictif.e@example.test', false, 'aucun_role', false),
      ('fictif.f@example.test', false, 'compte_desactive', false),
      ('fictif.g@example.test', false, 'aucun_role', false),
      ('fictif.h@example.test', true, '-', true),
      ('fictif.i@example.test', false, 'aucun_role', false)
    ) then
      raise exception 'ECHEC accès inattendu : % accès % refus % admin %', r.email, r.has_access, r.refusal, r.is_admin;
    end if;
  end loop;
  begin
    insert into bureau.google_accounts (user_id, workspace_email)
    values ('00000000-0000-4000-8000-00000000000e', 'fictif.e@example.test');
    raise exception 'ECHEC adresse hors @manssuetude.com acceptée';
  exception when check_violation or unique_violation then null;
  end;
  raise notice 'OK accès : actif avec rôle, admin ; refusé sans rôle, suspendu, compte désactivé, hors domaine';
end
$$;

-- 6. Cohérence avec le leader actif -------------------------------------------------------------
insert into public.commission_members (id, commission_id, user_id, role) values
  ('00000000-0000-4000-8000-0000000000d1', '00000000-0000-4000-8000-0000000000c1', '00000000-0000-4000-8000-000000000010', 'leader');
do $$
begin
  if not exists (select 1 from bureau.v_commission_leader_mismatch
                 where problem = 'attribution_sans_leader' and user_id = '00000000-0000-4000-8000-00000000000c') then
    raise exception 'ECHEC attribution de C (pas leader de X) non signalée';
  end if;
  if not exists (select 1 from bureau.v_commission_leader_mismatch
                 where problem = 'leader_sans_attribution' and user_id = '00000000-0000-4000-8000-000000000010') then
    raise exception 'ECHEC leader G sans attribution non signalé';
  end if;
  raise notice 'OK incohérences avec le leader actif signalées dans les deux sens';
end
$$;

-- 7. Motif obligatoire, aucune suppression, audit ----------------------------------------------------
do $$
begin
  if not exists (
    select 1 from bureau.audit_log
    where table_name = 'role_assignments' and action = 'insert' and reason = 'Test EB-007'
      and target_user_id = '00000000-0000-4000-8000-00000000000c'
      and actor_user_id = '00000000-0000-4000-8000-000000000011'
  ) then
    raise exception 'ECHEC attribution absente du journal (auteur, personne, raison)';
  end if;
  if not exists (select 1 from bureau.audit_log
                 where table_name = 'one_off_rights' and action = 'update' and reason = 'Test EB-007'
                   and target_user_id = '00000000-0000-4000-8000-000000000012') then
    raise exception 'ECHEC révocation absente du journal';
  end if;
  perform set_config('app.reason', '', true);
  begin
    insert into bureau.one_off_rights (user_id, module, part, level, reason, granted_by)
    values ('00000000-0000-4000-8000-00000000000e', 'seances', 'seances', 'read', 'x', '00000000-0000-4000-8000-000000000011');
    raise exception 'ECHEC droit ponctuel sans motif (app.reason) accepté';
  exception when raise_exception then
    if sqlerrm <> 'motif_obligatoire' then raise; end if;
  end;
  begin
    update bureau.role_assignments set reason = 'changement' where user_id = '00000000-0000-4000-8000-00000000000c';
    raise exception 'ECHEC modification d''attribution sans motif acceptée';
  exception when raise_exception then
    if sqlerrm <> 'motif_obligatoire' then raise; end if;
  end;
  begin
    delete from bureau.role_assignments where user_id = '00000000-0000-4000-8000-00000000000c';
    raise exception 'ECHEC suppression d''attribution acceptée';
  exception when raise_exception then
    if sqlerrm <> 'suppression_interdite' then raise; end if;
  end;
  begin
    delete from bureau.one_off_rights where user_id = '00000000-0000-4000-8000-00000000000a';
    raise exception 'ECHEC suppression de droit ponctuel acceptée';
  exception when raise_exception then
    if sqlerrm <> 'suppression_interdite' then raise; end if;
  end;
  begin
    delete from bureau.roles where code = 'vice_president';
    raise exception 'ECHEC suppression de rôle acceptée';
  exception when raise_exception then
    if sqlerrm <> 'suppression_interdite' then raise; end if;
  end;
  raise notice 'OK journal (auteur, personne, raison), motif obligatoire, aucune suppression';
end
$$;

-- 8. RLS toujours active, eb_api lit les nouveaux objets ---------------------------------------------
do $$
begin
  if exists (select 1 from pg_class c join pg_namespace n on n.oid = c.relnamespace
             where n.nspname in ('bureau', 'tresorerie') and c.relkind = 'r' and not c.relrowsecurity) then
    raise exception 'ECHEC une table bureau ou tresorerie sans RLS';
  end if;
  if not has_table_privilege('eb_api', 'bureau.v_bureau_access', 'select')
     or not has_table_privilege('eb_api', 'bureau.rights_catalog', 'select')
     or has_table_privilege('eb_api', 'bureau.rights_catalog', 'insert') then
    raise exception 'ECHEC droits d''eb_api sur les nouveaux objets';
  end if;
  raise notice 'OK RLS active partout, eb_api lit la liste et les vues sans pouvoir modifier la liste';
end
$$;

rollback;
