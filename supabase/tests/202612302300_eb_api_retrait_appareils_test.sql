-- Vérification de la migration 202612302300_eb_api_retrait_appareils.sql (EB-016).
-- À lancer après la migration, avec postgres :
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202612302300_eb_api_retrait_appareils_test.sql
-- Tout se passe dans une transaction annulée : aucune donnée ne reste. Données fictives.
-- L'absence de DELETE sur toutes les autres tables est vérifiée par 202612281200_role_eb_api_test.sql.

begin;

grant eb_api to current_user with inherit false, set true;

insert into public.users (id, email, first_name, last_name, role, status) values
  ('00000000-0000-4000-8000-0000000000b6', 'fictif.appareil@example.test', 'Fictif', 'Appareil', 'member', 'active');

set local role eb_api;
do $$
declare
  n integer;
begin
  insert into public.push_subscriptions (user_id, app, endpoint, keys) values
    ('00000000-0000-4000-8000-0000000000b6', 'eb', 'https://fcm.googleapis.com/fcm/send/test-sql', '{}');
  delete from public.push_subscriptions where endpoint = 'https://fcm.googleapis.com/fcm/send/test-sql';
  get diagnostics n = row_count;
  if n <> 1 then raise exception 'ECHEC eb_api ne retire pas un appareil'; end if;
  raise notice 'OK eb_api retire un appareil';
end
$$;
reset role;

rollback;
