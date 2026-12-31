-- Vérification de la migration 202612311200_audit_seances.sql (EB-025 à EB-033).
-- À lancer après la migration, avec postgres :
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202612311200_audit_seances_test.sql
-- Tout se passe dans une transaction annulée : aucune donnée ne reste. Données fictives.

begin;

grant eb_api to current_user with inherit false, set true;
grant em_api to current_user with inherit false, set true;

do $$
declare
  v_table text;
begin
  -- Anonymat : ces tables ne doivent jamais recevoir le trigger d'audit.
  select string_agg(c.relname, ', ') into v_table
  from pg_trigger t
  join pg_class c on c.oid = t.tgrelid
  join pg_namespace n on n.oid = c.relnamespace
  join pg_proc p on p.oid = t.tgfoid
  where n.nspname = 'public' and p.proname = 'audit_row'
    and c.relname in ('session_registrations', 'poll_votes', 'questionnaire_responses', 'questionnaire_answers');
  if v_table is not null then
    raise exception 'ECHEC anonymat : trigger d''audit sur %', v_table;
  end if;
  raise notice 'OK avis, votes et réponses jamais journalisés';

  foreach v_table in array array[
    'sessions', 'locations', 'themes', 'theme_proposal_windows', 'polls', 'poll_questions', 'poll_options',
    'questionnaires', 'questionnaire_questions', 'questionnaire_options'
  ] loop
    if not exists (
      select 1 from pg_trigger t join pg_proc p on p.oid = t.tgfoid
      where t.tgrelid = ('public.' || v_table)::regclass and p.proname = 'audit_row'
    ) then
      raise exception 'ECHEC public.% sans trigger d''audit', v_table;
    end if;
  end loop;
  raise notice 'OK trigger d''audit sur les 10 tables';

  foreach v_table in array array['theme_votes', 'theme_vote_options'] loop
    if has_table_privilege('eb_api', 'bureau.' || v_table, 'update, delete') then
      raise exception 'ECHEC eb_api modifie ou supprime dans bureau.%', v_table;
    end if;
    if has_table_privilege('em_api', 'bureau.' || v_table, 'select, insert, update, delete') then
      raise exception 'ECHEC em_api a un droit sur bureau.%', v_table;
    end if;
  end loop;
  if has_table_privilege('em_api', 'bureau.v_sessions', 'select')
    or has_table_privilege('anon', 'bureau.v_sessions', 'select') then
    raise exception 'ECHEC bureau.v_sessions lisible hors de l''EB';
  end if;
  raise notice 'OK droits d''eb_api et d''em_api';
end
$$;

insert into public.users (id, email, first_name, last_name, role, status) values
  ('00000000-0000-4000-8000-0000000000e1', 'fictif.membre@example.test', 'Fictif', 'Membre', 'member', 'active'),
  ('00000000-0000-4000-8000-0000000000e2', 'fictif.invite@example.test', 'Fictif', 'Invité', 'guest', 'active');

set local role eb_api;
select set_config('app.name', 'eb', true),
       set_config('app.actor_user_id', '00000000-0000-4000-8000-0000000000e1', true),
       set_config('app.reason', 'Raison fictive', true);

insert into public.sessions (id, title, type, date, start_time, end_time, max_participants, status, rating_reminder_sent) values
  ('00000000-0000-4000-8000-0000000000f1', 'À venir', 'group', bureau.today_paris() + 7, '18:30', '20:30', 30, 'upcoming', false),
  -- État enregistré faux : la vue ne s'y fie pas.
  ('00000000-0000-4000-8000-0000000000f2', 'Passée', 'group', bureau.today_paris() - 7, '18:30', '20:30', 30, 'upcoming', false),
  ('00000000-0000-4000-8000-0000000000f3', 'Du jour', 'group', bureau.today_paris(), null, null, 30, 'upcoming', false),
  ('00000000-0000-4000-8000-0000000000f4', 'Annulée', 'group', bureau.today_paris() + 7, '18:30', '20:30', 30, 'cancelled', false),
  ('00000000-0000-4000-8000-0000000000f5', 'Sans date', 'group', null, null, null, 30, 'upcoming', false);

insert into public.session_registrations (id, session_id, user_id, source, rating) values
  (gen_random_uuid(), '00000000-0000-4000-8000-0000000000f2', '00000000-0000-4000-8000-0000000000e1', 'app', 4),
  (gen_random_uuid(), '00000000-0000-4000-8000-0000000000f2', '00000000-0000-4000-8000-0000000000e2', 'app', 5);

do $$
declare
  v_states text;
  v_row record;
begin
  select string_agg(status, ',' order by session_id) into v_states
  from bureau.v_sessions where session_id::text like '00000000-0000-4000-8000-0000000000f%';
  if v_states <> 'upcoming,completed,ongoing,cancelled,upcoming' then
    raise exception 'ECHEC états des séances : %', v_states;
  end if;
  select * into v_row from bureau.v_sessions where session_id = '00000000-0000-4000-8000-0000000000f2';
  if (v_row.registered_count, v_row.member_count, v_row.guest_count, v_row.rating_count, v_row.average_rating)
    is distinct from (2, 1, 1, 2, 4.50) then
    raise exception 'ECHEC compteurs : %', v_row;
  end if;
  select * into v_row from bureau.v_sessions where session_id = '00000000-0000-4000-8000-0000000000f1';
  if v_row.registered_count <> 0 or v_row.average_rating is not null
    or (v_row.starts_at at time zone 'Europe/Paris')::time <> '18:30' then
    raise exception 'ECHEC séance sans inscrit : %', v_row;
  end if;
  raise notice 'OK bureau.v_sessions : états et compteurs';
end
$$;

do $$
declare
  v_id constant uuid := '00000000-0000-4000-8000-0000000000f1';
  v_count int;
begin
  -- Écritures automatiques de l'EM : rien au journal.
  update public.sessions set status = 'completed', registered = 4, average_grade = 3, updated_at = now() where id = v_id;
  select count(*) into v_count from bureau.audit_log where table_name = 'sessions' and row_id = v_id::text;
  if v_count <> 1 then
    raise exception 'ECHEC état ou compteur journalisé (% lignes)', v_count;
  end if;
  update public.sessions set title = 'Renommée' where id = v_id;
  update public.sessions set status = 'cancelled' where id = v_id;
  select count(*) into v_count from bureau.audit_log
  where table_name = 'sessions' and row_id = v_id::text and action = 'update' and reason = 'Raison fictive'
    and actor_user_id = '00000000-0000-4000-8000-0000000000e1';
  if v_count <> 2 then
    raise exception 'ECHEC modification ou annulation absente du journal (% lignes)', v_count;
  end if;
  raise notice 'OK journal des séances sans les écritures automatiques';
end
$$;

-- Un vote de thèmes, et le lien de chaque choix vers son thème.
insert into public.theme_proposal_windows (id, start_date, end_date, is_active)
values ('00000000-0000-4000-8000-0000000000a1', now(), now(), false);
insert into public.themes (id, title, description, status) values
  ('00000000-0000-4000-8000-0000000000b1', 'Même titre', 'Fictif', 'approved'),
  ('00000000-0000-4000-8000-0000000000b2', 'Même titre', 'Fictif', 'approved');
insert into public.polls (id, title, status, start_date, anonymous)
values ('00000000-0000-4000-8000-0000000000c1', 'Titre libre', 'active', bureau.today_paris(), true);
insert into public.poll_questions (id, poll_id, question)
values ('00000000-0000-4000-8000-0000000000c2', '00000000-0000-4000-8000-0000000000c1', 'Quel thème ?');
insert into public.poll_options (id, question_id, label) values
  ('00000000-0000-4000-8000-0000000000d1', '00000000-0000-4000-8000-0000000000c2', 'Même titre'),
  ('00000000-0000-4000-8000-0000000000d2', '00000000-0000-4000-8000-0000000000c2', 'Même titre'),
  ('00000000-0000-4000-8000-0000000000d3', '00000000-0000-4000-8000-0000000000c2', 'Même titre');
insert into bureau.theme_votes (poll_id, theme_proposal_window_id)
values ('00000000-0000-4000-8000-0000000000c1', '00000000-0000-4000-8000-0000000000a1');
insert into bureau.theme_vote_options (poll_option_id, poll_id, theme_id) values
  ('00000000-0000-4000-8000-0000000000d1', '00000000-0000-4000-8000-0000000000c1', '00000000-0000-4000-8000-0000000000b1'),
  ('00000000-0000-4000-8000-0000000000d2', '00000000-0000-4000-8000-0000000000c1', '00000000-0000-4000-8000-0000000000b2');

-- Anonymat : un compteur mis à jour pendant un vote ne laisse aucune trace.
update public.poll_options set votes = 1, percentage = 100 where id = '00000000-0000-4000-8000-0000000000d1';
update public.polls set total_responses = 1, participation = 50, updated_at = now() where id = '00000000-0000-4000-8000-0000000000c1';
update public.themes set likes = 1 where id = '00000000-0000-4000-8000-0000000000b1';

do $$
begin
  if exists (select 1 from bureau.audit_log where action = 'update' and table_name in ('poll_options', 'polls', 'themes')) then
    raise exception 'ECHEC anonymat : compteur de votes journalisé';
  end if;
  update public.polls set status = 'completed' where id = '00000000-0000-4000-8000-0000000000c1';
  if not exists (select 1 from bureau.audit_log where action = 'update' and table_name = 'polls') then
    raise exception 'ECHEC clôture d''un sondage absente du journal';
  end if;
  raise notice 'OK compteurs de votes jamais journalisés, clôture tracée';
  begin
    insert into bureau.theme_vote_options (poll_option_id, poll_id, theme_id) values
      ('00000000-0000-4000-8000-0000000000d3', '00000000-0000-4000-8000-0000000000c1', '00000000-0000-4000-8000-0000000000b1');
    raise exception 'ECHEC même thème deux fois dans un vote';
  exception when unique_violation then
    raise notice 'OK un thème une seule fois par vote';
  end;
  if (select count(*) from bureau.audit_log
      where table_name in ('theme_votes', 'theme_vote_options') and reason = 'Raison fictive' and row_id is not null) <> 3 then
    raise exception 'ECHEC vote de thèmes absent du journal';
  end if;
  raise notice 'OK vote de thèmes tracé';
end
$$;
reset role;

-- L'EM ne supprime plus de sondage (EM-026).
set local role em_api;
do $$
begin
  delete from public.polls where id = '00000000-0000-4000-8000-0000000000c1';
  raise exception 'ECHEC em_api supprime un sondage';
exception when insufficient_privilege then
  raise notice 'OK em_api ne supprime pas un sondage';
end
$$;
reset role;

-- Un sondage retiré par le propriétaire de la base ne laisse aucun lien orphelin.
delete from public.polls where id = '00000000-0000-4000-8000-0000000000c1';
do $$
begin
  if exists (select 1 from bureau.theme_votes where poll_id = '00000000-0000-4000-8000-0000000000c1')
    or exists (select 1 from bureau.theme_vote_options where poll_id = '00000000-0000-4000-8000-0000000000c1') then
    raise exception 'ECHEC lien orphelin après la suppression du sondage';
  end if;
  raise notice 'OK aucun lien orphelin après la suppression d''un sondage';
end
$$;

rollback;
