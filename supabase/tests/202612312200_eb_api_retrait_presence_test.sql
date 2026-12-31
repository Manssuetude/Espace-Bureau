-- Vérification de la migration 202612312200_eb_api_retrait_presence.sql (EB-029).
-- À lancer après la migration, avec postgres :
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202612312200_eb_api_retrait_presence_test.sql
-- Tout se passe dans une transaction annulée : aucune donnée ne reste. Données fictives.

begin;

grant eb_api to current_user with inherit false, set true;

do $$
declare
  v text;
begin
  select string_agg(c.relname, ', ' order by c.relname) into v
  from pg_class c
  where c.relnamespace = 'public'::regnamespace and c.relkind in ('r', 'p')
    and has_table_privilege('eb_api', c.oid, 'delete');
  if v is distinct from 'locations, push_subscriptions, session_attendances' then
    raise exception 'ECHEC DELETE d''eb_api dans public : %', v;
  end if;
  raise notice 'OK DELETE sur les présences, les appareils et les salles (EB-030), sur aucune autre table de public';
end
$$;

insert into public.users (id, email, first_name, last_name, role, status) values
  ('00000000-0000-4000-8000-0000000000e1', 'fictif.membre@example.test', 'Fictif', 'Membre', 'member', 'active');
insert into public.sessions (id, title, type, status, max_participants, rating_reminder_sent) values
  ('00000000-0000-4000-8000-0000000000f1', 'Séance fictive', 'group', 'upcoming', 30, false);
insert into public.session_registrations (id, session_id, user_id, source, registered_at) values
  ('00000000-0000-4000-8000-0000000000d1', '00000000-0000-4000-8000-0000000000f1',
   '00000000-0000-4000-8000-0000000000e1', 'app', timezone('utc', now()));

set local role eb_api;
select set_config('app.name', 'eb', true),
       set_config('app.actor_user_id', '00000000-0000-4000-8000-0000000000e1', true),
       set_config('app.reason', 'Raison fictive', true);

do $$
declare
  v_id uuid;
  n integer;
begin
  insert into public.session_attendances (session_id, user_id, method) values
    ('00000000-0000-4000-8000-0000000000f1', '00000000-0000-4000-8000-0000000000e1', 'manual')
  returning id into v_id;
  delete from public.session_attendances where id = v_id;
  get diagnostics n = row_count;
  if n <> 1 then raise exception 'ECHEC eb_api ne retire pas une présence'; end if;

  if not exists (
    select 1 from bureau.audit_log
    where schema_name = 'public' and table_name = 'session_attendances' and action = 'delete' and row_id = v_id::text
      and actor_user_id = '00000000-0000-4000-8000-0000000000e1' and reason = 'Raison fictive'
      and before ->> 'user_id' = '00000000-0000-4000-8000-0000000000e1' and before ->> 'method' = 'manual'
  ) then
    raise exception 'ECHEC présence retirée absente du journal';
  end if;
  raise notice 'OK une présence se retire, et la ligne reste au journal avec l''auteur et la raison';

  begin
    delete from public.session_registrations where id = '00000000-0000-4000-8000-0000000000d1';
    raise exception 'ECHEC eb_api supprime une inscription';
  exception when insufficient_privilege then
    raise notice 'OK refus : supprimer une inscription';
  end;
end
$$;
reset role;

rollback;
