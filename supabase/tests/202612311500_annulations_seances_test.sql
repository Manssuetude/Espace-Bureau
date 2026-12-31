-- Vérification de la migration 202612311500_annulations_seances.sql (EB-025).
-- À lancer après la migration, avec postgres :
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202612311500_annulations_seances_test.sql
-- Tout se passe dans une transaction annulée : aucune donnée ne reste. Données fictives.
-- Le mode de la vue et l'absence de tout autre droit d'em_api sont vérifiés par
-- 202612291800_vues_em_api_test.sql.

begin;

grant em_api, eb_api to current_user with inherit false, set true;

do $$
begin
  if has_table_privilege('eb_api', 'bureau.session_cancellations', 'delete') then
    raise exception 'ECHEC eb_api peut supprimer une annulation';
  end if;
  if (select array_agg(column_name::text order by ordinal_position) from information_schema.columns
      where table_schema = 'bureau' and table_name = 'v_annulations_seances')
     is distinct from array['session_id', 'reason', 'cancelled_at'] then
    raise exception 'ECHEC la vue ne donne pas exactement séance, raison et date';
  end if;
  raise notice 'OK droits d''eb_api et colonnes de la vue';
end
$$;

insert into public.users (id, email, first_name, last_name, role, status) values
  ('00000000-0000-4000-8000-0000000000d1', 'fictif.annulation@example.test', 'Fictif', 'Annulation', 'member', 'active');
insert into public.sessions (id, title, type, status, date, max_participants, rating_reminder_sent) values
  ('00000000-0000-4000-8000-0000000000d2', 'Séance annulée fictive', 'workshop', 'cancelled', '2098-01-10', 30, false),
  ('00000000-0000-4000-8000-0000000000d3', 'Séance rouverte fictive', 'workshop', 'upcoming', '2098-01-11', 30, false);

select set_config('app.name', 'eb', true),
       set_config('app.actor_user_id', '00000000-0000-4000-8000-0000000000d1', true),
       set_config('app.reason', 'Raison fictive', true);

-- 1. L'EB écrit ; raison obligatoire ; journal ----------------------------------------------------
set local role eb_api;
do $$
declare
  v_actor constant uuid := '00000000-0000-4000-8000-0000000000d1';
begin
  begin
    insert into bureau.session_cancellations (session_id, reason, cancelled_by)
    values ('00000000-0000-4000-8000-0000000000d2', '  ', v_actor);
    raise exception 'ECHEC annulation sans raison acceptée';
  exception when check_violation then null;
  end;
  begin
    insert into bureau.session_cancellations (session_id, reason)
    values ('00000000-0000-4000-8000-0000000000d2', 'Raison fictive');
    raise exception 'ECHEC annulation sans auteur acceptée';
  exception when not_null_violation then null;
  end;
  raise notice 'OK annulation sans raison ou sans auteur refusée';

  insert into bureau.session_cancellations (session_id, reason, cancelled_by) values
    ('00000000-0000-4000-8000-0000000000d2', 'Raison fictive', v_actor),
    ('00000000-0000-4000-8000-0000000000d3', 'Raison fictive', v_actor);
  if not exists (
    select 1 from bureau.audit_log
    where table_name = 'session_cancellations' and row_id = '00000000-0000-4000-8000-0000000000d2'
      and actor_user_id = v_actor and reason = 'Raison fictive'
  ) then
    raise exception 'ECHEC annulation absente du journal';
  end if;
  raise notice 'OK annulation tracée au journal';
end
$$;
reset role;

-- 2. L'EM lit la vue, jamais la table --------------------------------------------------------------
set local role em_api;
do $$
begin
  if (select array_agg(session_id) from bureau.v_annulations_seances
      where session_id in ('00000000-0000-4000-8000-0000000000d2', '00000000-0000-4000-8000-0000000000d3')
        and reason = 'Raison fictive' and cancelled_at is not null)
     is distinct from array['00000000-0000-4000-8000-0000000000d2'::uuid] then
    raise exception 'ECHEC em_api doit lire la raison de la séance annulée, et d''elle seule';
  end if;
  raise notice 'OK em_api lit la raison et la date, seulement si la séance est annulée';

  begin
    perform 1 from bureau.session_cancellations limit 1;
    raise exception 'ECHEC em_api lit bureau.session_cancellations';
  exception when insufficient_privilege then null;
  end;
  begin
    update bureau.v_annulations_seances set reason = 'x';
    raise exception 'ECHEC em_api écrit par la vue';
  exception when insufficient_privilege or object_not_in_prerequisite_state then null;
  end;
  raise notice 'OK em_api ne lit pas la table et n''écrit rien';
end
$$;
reset role;

rollback;
