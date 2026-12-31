-- Vérification de la migration 202701010000_demandes_invitation.sql (EB-112).
-- À lancer après la migration, avec postgres :
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202701010000_demandes_invitation_test.sql
-- Tout se passe dans une transaction annulée : aucune donnée ne reste. Données fictives.
-- Le mode de la vue et l'absence de tout autre droit d'em_api sont vérifiés par
-- 202612291800_vues_em_api_test.sql.

begin;

grant em_api, eb_api to current_user with inherit false, set true;

do $$
begin
  if has_table_privilege('eb_api', 'public.invitation_requests', 'insert, update, delete')
     or has_column_privilege('eb_api', 'public.invitation_requests', 'email', 'update')
     or has_column_privilege('eb_api', 'public.invitation_requests', 'reason', 'update') then
    raise exception 'ECHEC eb_api peut écrire autre chose que la réponse à une demande';
  end if;
  if has_table_privilege('eb_api', 'bureau.invitation_request_refusals', 'update, delete') then
    raise exception 'ECHEC eb_api peut modifier ou supprimer un refus';
  end if;
  if (select array_agg(column_name::text order by ordinal_position) from information_schema.columns
      where table_schema = 'bureau' and table_name = 'v_refus_invitations')
     is distinct from array['request_id', 'reason', 'refused_at'] then
    raise exception 'ECHEC la vue ne donne pas exactement demande, raison et date';
  end if;
  raise notice 'OK droits d''eb_api et colonnes de la vue';
end
$$;

insert into public.users (id, email, first_name, last_name, role, status) values
  ('00000000-0000-4000-8000-0000000000e1', 'fictif.demande@example.test', 'Fictif', 'Demande', 'member', 'active');
insert into public.sessions (id, title, type, status, date, max_participants, rating_reminder_sent) values
  ('00000000-0000-4000-8000-0000000000e2', 'Séance demandée fictive', 'workshop', 'upcoming', '2098-01-10', 30, false);
insert into public.invitation_requests (id, email, full_name, reason, session_id, requested_by, status) values
  ('00000000-0000-4000-8000-0000000000e3', 'fictif.un@example.test', 'Fictif Un', 'Raison du membre', '00000000-0000-4000-8000-0000000000e2', '00000000-0000-4000-8000-0000000000e1', 'pending'),
  ('00000000-0000-4000-8000-0000000000e4', 'fictif.deux@example.test', 'Fictif Deux', 'Raison du membre', '00000000-0000-4000-8000-0000000000e2', '00000000-0000-4000-8000-0000000000e1', 'pending');

select set_config('app.name', 'eb', true),
       set_config('app.actor_user_id', '00000000-0000-4000-8000-0000000000e1', true),
       set_config('app.reason', 'Raison fictive', true);

-- 1. L'EB répond ; raison obligatoire ; journal sans le code du lien ----------------------------
set local role eb_api;
do $$
declare
  v_actor constant uuid := '00000000-0000-4000-8000-0000000000e1';
begin
  begin
    insert into bureau.invitation_request_refusals (request_id, reason, refused_by) values ('00000000-0000-4000-8000-0000000000e3', '  ', v_actor);
    raise exception 'ECHEC refus sans raison accepté';
  exception when check_violation then null;
  end;
  update public.invitation_requests set status = 'rejected', reviewed_by = v_actor where id = '00000000-0000-4000-8000-0000000000e3';
  -- La seconde demande reste en attente : sa raison ne doit pas sortir de la vue.
  insert into bureau.invitation_request_refusals (request_id, reason, refused_by) values
    ('00000000-0000-4000-8000-0000000000e3', 'Raison fictive', v_actor), ('00000000-0000-4000-8000-0000000000e4', 'Raison fictive', v_actor);
  if (select count(*) from bureau.audit_log
      where actor_user_id = v_actor and reason = 'Raison fictive'
        and ((table_name = 'invitation_requests' and row_id = '00000000-0000-4000-8000-0000000000e3' and after ->> 'status' = 'rejected')
          or (table_name = 'invitation_request_refusals' and row_id = '00000000-0000-4000-8000-0000000000e3'))) <> 2 then
    raise exception 'ECHEC refus absent du journal';
  end if;

  insert into public.session_invites (id, code, email, session_id, created_by, expires_at, status, origin)
  values ('00000000-0000-4000-8000-0000000000e5', 'code-secret-fictif', 'fictif.un@example.test', '00000000-0000-4000-8000-0000000000e2', v_actor, '2098-01-01', 'pending', 'member_request');
  update public.session_invites set status = 'expired' where id = '00000000-0000-4000-8000-0000000000e5';
  update public.session_invites set status = 'cancelled' where id = '00000000-0000-4000-8000-0000000000e5';
  if (select array_agg(action order by id) from bureau.audit_log where table_name = 'session_invites' and row_id = '00000000-0000-4000-8000-0000000000e5')
     is distinct from array['insert', 'update'] then
    raise exception 'ECHEC le journal doit garder la création et l''annulation d''une invitation, et rien d''autre';
  end if;
  if exists (select 1 from bureau.audit_log a
             where a.table_name = 'session_invites' and a.row_id = '00000000-0000-4000-8000-0000000000e5'
               and (a.before ? 'code' or a.after ? 'code' or to_jsonb(a)::text like '%code-secret-fictif%')) then
    raise exception 'ECHEC le code du lien est dans le journal';
  end if;
  raise notice 'OK réponse et invitation tracées, sans le code du lien';
end
$$;
reset role;

-- 2. L'EM lit la vue, jamais la table -----------------------------------------------------------
set local role em_api;
do $$
begin
  if (select array_agg(request_id) from bureau.v_refus_invitations where request_id in ('00000000-0000-4000-8000-0000000000e3', '00000000-0000-4000-8000-0000000000e4'))
     is distinct from array['00000000-0000-4000-8000-0000000000e3'::uuid] then
    raise exception 'ECHEC em_api doit lire la raison de la demande refusée, et d''elle seule';
  end if;
  begin
    perform 1 from bureau.invitation_request_refusals limit 1;
    raise exception 'ECHEC em_api lit bureau.invitation_request_refusals';
  exception when insufficient_privilege then null;
  end;
  begin
    update bureau.v_refus_invitations set reason = 'x';
    raise exception 'ECHEC em_api écrit par la vue';
  exception when insufficient_privilege or object_not_in_prerequisite_state then null;
  end;
  raise notice 'OK em_api lit la raison d''un refus, sans la table ni l''auteur';
end
$$;
reset role;

rollback;
