-- Vérification de la migration 202612302330_suspensions_membres.sql (EB-022).
-- À lancer après la migration, avec postgres :
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202612302330_suspensions_membres_test.sql
-- Tout se passe dans une transaction annulée : aucune donnée ne reste. Données fictives.
-- RLS, anon et authenticated : vérifiés sur toutes les tables par 202612231200_schemas_bureau_tresorerie_test.sql.

begin;

grant eb_api to current_user with inherit false, set true;

do $$
begin
  if has_table_privilege('em_api', 'bureau.member_suspensions', 'select, insert, update, delete') then
    raise exception 'ECHEC em_api a un droit sur bureau.member_suspensions';
  end if;
  if has_table_privilege('eb_api', 'bureau.member_suspensions', 'delete') then
    raise exception 'ECHEC eb_api peut supprimer une suspension';
  end if;
  raise notice 'OK droits de em_api et eb_api';
end
$$;

insert into public.users (id, email, first_name, last_name, role, status) values
  ('00000000-0000-4000-8000-0000000000c1', 'fictif.suspendu@example.test', 'Fictif', 'Suspendu', 'member', 'active'),
  ('00000000-0000-4000-8000-0000000000c2', 'fictif.auteur@example.test', 'Fictif', 'Auteur', 'member', 'active');

set local role eb_api;
select set_config('app.name', 'eb', true),
       set_config('app.actor_user_id', '00000000-0000-4000-8000-0000000000c2', true),
       set_config('app.reason', 'Raison fictive', true);

do $$
declare
  v_user constant uuid := '00000000-0000-4000-8000-0000000000c1';
  v_actor constant uuid := '00000000-0000-4000-8000-0000000000c2';
  v_id uuid;
begin
  begin
    insert into bureau.member_suspensions (user_id, starts_on, reason, suspended_by) values (v_user, '2026-01-01', '  ', v_actor);
    raise exception 'ECHEC suspension sans raison acceptée';
  exception when check_violation then
    raise notice 'OK suspension sans raison refusée';
  end;
  begin
    insert into bureau.member_suspensions (user_id, reason, suspended_by) values (v_user, 'Raison fictive', v_actor);
    raise exception 'ECHEC suspension sans date acceptée';
  exception when not_null_violation then
    raise notice 'OK suspension sans date refusée';
  end;

  insert into bureau.member_suspensions (user_id, starts_on, reason, suspended_by)
  values (v_user, '2026-01-01', 'Raison fictive', v_actor) returning id into v_id;
  begin
    insert into bureau.member_suspensions (user_id, starts_on, reason, suspended_by) values (v_user, '2026-01-02', 'Autre', v_actor);
    raise exception 'ECHEC deux suspensions en cours acceptées';
  exception when unique_violation then
    raise notice 'OK une seule suspension en cours';
  end;

  begin
    update bureau.member_suspensions set ended_at = now() where id = v_id;
    raise exception 'ECHEC réactivation sans auteur ni raison acceptée';
  exception when check_violation then
    raise notice 'OK réactivation sans auteur ni raison refusée';
  end;
  update bureau.member_suspensions set ended_at = now(), ended_by = v_actor, end_reason = 'Retour fictif' where id = v_id;
  insert into bureau.member_suspensions (user_id, starts_on, reason, suspended_by) values (v_user, '2026-02-01', 'Seconde', v_actor);
  raise notice 'OK nouvelle suspension après une réactivation';

  if (select count(*) from bureau.audit_log
      where table_name = 'member_suspensions' and target_user_id = v_user and actor_user_id = v_actor
        and reason = 'Raison fictive') <> 3 then
    raise exception 'ECHEC suspensions absentes du journal, ou sans auteur, personne ni raison';
  end if;
  raise notice 'OK suspensions tracées au journal';
end
$$;
reset role;

rollback;
