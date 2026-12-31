-- Vérification de la migration 202701010100_demandes_site.sql (EB-044).
-- À lancer après la migration, avec postgres :
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202701010100_demandes_site_test.sql
-- Tout se passe dans une transaction annulée : aucune donnée ne reste. Données fictives.

begin;

grant em_api, eb_api to current_user with inherit false, set true;

do $$
begin
  if has_table_privilege('eb_api', 'bureau.website_guest_requests', 'delete') then
    raise exception 'ECHEC eb_api peut supprimer une demande du site';
  end if;
  if has_table_privilege('em_api', 'bureau.website_guest_requests', 'select, insert, update, delete')
     or has_table_privilege('anon', 'bureau.website_guest_requests', 'select, insert')
     or has_table_privilege('authenticated', 'bureau.website_guest_requests', 'select, insert') then
    raise exception 'ECHEC un autre rôle qu''eb_api atteint les demandes du site';
  end if;
  raise notice 'OK seul eb_api atteint les demandes du site, sans suppression';
end
$$;

insert into public.users (id, email, first_name, last_name, role, status) values
  ('00000000-0000-4000-8000-0000000000f1', 'fictif.site@example.test', 'Fictif', 'Site', 'member', 'active');
select set_config('app.name', 'eb', true),
       set_config('app.actor_user_id', '00000000-0000-4000-8000-0000000000f1', true),
       set_config('app.reason', 'Raison fictive', true);

set local role eb_api;
do $$
declare
  v_actor constant uuid := '00000000-0000-4000-8000-0000000000f1';
begin
  insert into bureau.website_guest_requests
    (id, submission_id, first_name, last_name, email, phone, participation_reason, motivation, consent_version, submitted_at)
  values ('00000000-0000-4000-8000-0000000000f2', '00000000-0000-4000-8000-0000000000f2', 'PrenomSecret', 'NomSecret', 'secret@example.test', '0600000000', 'MotifSecret', 'TexteSecret', 'v1', now());
  begin
    insert into bureau.website_guest_requests (submission_id, first_name, last_name, email, consent_version, submitted_at)
    values ('00000000-0000-4000-8000-0000000000f3', 'Fictif', 'Deux', 'SECRET@example.test', 'v1', now());
    raise exception 'ECHEC deux demandes en attente pour la même adresse';
  exception when unique_violation then null;
  end;
  begin
    update bureau.website_guest_requests set status = 'rejected', reviewed_by = v_actor, reviewed_at = now() where id = '00000000-0000-4000-8000-0000000000f2';
    raise exception 'ECHEC refus sans raison accepté';
  exception when check_violation then null;
  end;
  update bureau.website_guest_requests
  set status = 'rejected', reviewed_by = v_actor, reviewed_at = now(), refusal_reason = 'Raison fictive' where id = '00000000-0000-4000-8000-0000000000f2';
  begin
    update bureau.website_guest_requests set erased_at = now() where id = '00000000-0000-4000-8000-0000000000f2';
    raise exception 'ECHEC demande dite effacée avec ses données';
  exception when check_violation then null;
  end;
  update bureau.website_guest_requests
  set erased_at = now(), first_name = null, last_name = null, email = null, phone = null,
      participation_reason = null, motivation = null, refusal_reason = null where id = '00000000-0000-4000-8000-0000000000f2';
  if (select count(*) from bureau.audit_log where table_name = 'website_guest_requests' and row_id = '00000000-0000-4000-8000-0000000000f2') <> 3 then
    raise exception 'ECHEC arrivée, réponse et effacement doivent être au journal';
  end if;
  if exists (select 1 from bureau.audit_log a where a.table_name = 'website_guest_requests'
             and to_jsonb(a)::text ~* 'secret|0600000000') then
    raise exception 'ECHEC des données personnelles de la demande sont dans le journal';
  end if;
  raise notice 'OK une demande par adresse, refus motivé, effacement, journal sans données personnelles';
end
$$;
reset role;

rollback;
