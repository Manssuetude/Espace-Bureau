-- Vérification de la migration 202701010200_suivi_nouveaux_membres.sql (EB-042, EB-041).
-- À lancer après la migration, avec postgres :
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202701010200_suivi_nouveaux_membres_test.sql
-- Tout se passe dans une transaction annulée : aucune donnée ne reste. Données fictives.

begin;

grant em_api, eb_api to current_user with inherit false, set true;

do $$
begin
  if has_table_privilege('eb_api', 'bureau.new_member_progress', 'delete')
     or has_table_privilege('em_api', 'bureau.new_member_progress', 'select')
     or has_table_privilege('em_api', 'bureau.v_suivi_nouveaux_membres', 'select') then
    raise exception 'ECHEC droits de trop sur le suivi';
  end if;
  raise notice 'OK le suivi reste dans l''EB, sans suppression';
end
$$;

insert into public.users (id, email, first_name, last_name, role, status, member_since, last_login) values
  ('00000000-0000-4000-8000-0000000000f1', 'fictif.nouveau@example.test', 'Fictif', 'Nouveau', 'member', 'active', '2026-12-10 10:00', '2026-12-09 10:00'),
  ('00000000-0000-4000-8000-0000000000f2', 'fictif.invite@example.test', 'Fictif', 'Invité', 'guest', 'active', '2026-12-10 10:00', null),
  ('00000000-0000-4000-8000-0000000000f3', 'fictif.suspendu@example.test', 'Fictif', 'Suspendu', 'member', 'suspended', '2026-12-10 10:00', null);
insert into public.sessions (id, title, type, status, date, max_participants, rating_reminder_sent) values
  ('00000000-0000-4000-8000-0000000000f4', 'Séance comme invité', 'group', 'completed', '2026-12-10', 30, false),
  ('00000000-0000-4000-8000-0000000000f5', 'Séance comme membre', 'group', 'completed', '2026-12-17', 30, false);
insert into public.session_attendances (session_id, user_id, method, recorded_at) values
  ('00000000-0000-4000-8000-0000000000f4', '00000000-0000-4000-8000-0000000000f1', 'manual', '2026-12-10 09:00+00');

-- 1. Rien de fait : une connexion et une présence d'avant la validation ne comptent pas ------------
set local role eb_api;
do $$
declare
  v bureau.v_suivi_nouveaux_membres;
begin
  if exists (select 1 from bureau.v_suivi_nouveaux_membres
             where user_id in ('00000000-0000-4000-8000-0000000000f2', '00000000-0000-4000-8000-0000000000f3')) then
    raise exception 'ECHEC un invité ou un membre suspendu est suivi';
  end if;
  select * into strict v from bureau.v_suivi_nouveaux_membres where user_id = '00000000-0000-4000-8000-0000000000f1';
  if v.premiere_connexion or v.profil_rempli or v.premiere_seance or v.commission_rejointe
     or v.membre_depuis <> '2026-12-10'
     or v.champs_manquants <> array['telephone', 'date_naissance', 'contact_urgence', 'photo', 'bio'] then
    raise exception 'ECHEC étapes d''un membre qui n''a rien fait : %', v;
  end if;
  raise notice 'OK aucune étape faite, champs manquants nommés';
end
$$;
reset role;

-- 2. Chaque étape se coche seule ----------------------------------------------------------------
update public.users set last_login = '2026-12-11 08:00', phone = '0600000000', birth_date = '1990-01-01',
  avatar_url = 'https://example.test/photo.jpg', bio = 'Bio fictive', emergency_contact = '{"name": "Fictif", "phone": " "}'
where id = '00000000-0000-4000-8000-0000000000f1';
insert into public.session_attendances (session_id, user_id, method) values
  ('00000000-0000-4000-8000-0000000000f5', '00000000-0000-4000-8000-0000000000f1', 'manual');
set local role eb_api;
do $$
declare
  v bureau.v_suivi_nouveaux_membres;
begin
  select * into strict v from bureau.v_suivi_nouveaux_membres where user_id = '00000000-0000-4000-8000-0000000000f1';
  if not v.premiere_connexion or not v.premiere_seance or v.profil_rempli
     or v.champs_manquants <> array['contact_urgence'] then
    raise exception 'ECHEC étapes après une connexion et une séance : %', v;
  end if;
  begin
    insert into bureau.new_member_progress (user_id, steps, progressed_on)
    values ('00000000-0000-4000-8000-0000000000f1', array['inconnue'], '2026-12-17');
    raise exception 'ECHEC étape inconnue acceptée';
  exception when check_violation then null;
  end;
  insert into bureau.new_member_progress (user_id, steps, progressed_on)
  values ('00000000-0000-4000-8000-0000000000f1', array['premiere_connexion', 'premiere_seance'], '2026-12-17');
  raise notice 'OK étapes cochées toutes seules, dernier progrès noté';
end
$$;
reset role;

-- 3. L'EM lit les textes du mail n°2, pas ceux du mail n°1 ----------------------------------------
insert into bureau.settings (module, key, value) values ('integration', 'mail_validation_objet', '"Interne"')
on conflict (module, key) do nothing;
set local role em_api;
do $$
begin
  if (select array_agg(key order by key) from bureau.v_parametres_em where module = 'integration')
     is distinct from array['mail_premiers_pas_documents', 'mail_premiers_pas_objet', 'mail_premiers_pas_texte'] then
    raise exception 'ECHEC em_api ne voit pas exactement les trois clés du mail n°2';
  end if;
  raise notice 'OK em_api lit le mail n°2, rien d''autre de l''Intégration';
end
$$;
reset role;

rollback;
