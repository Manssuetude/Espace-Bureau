-- Vérification de la migration 202612302200_parametres_em.sql (EB-015).
-- À lancer après la migration, avec postgres :
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202612302200_parametres_em_test.sql
-- Tout se passe dans une transaction annulée : aucune donnée ne reste. Données fictives.
-- Le mode de la vue et l'absence de tout autre droit d'em_api sont vérifiés par
-- 202612291800_vues_em_api_test.sql.

begin;

grant em_api, eb_api to current_user with inherit false, set true;

insert into public.users (id, email, first_name, last_name, role, status) values
  ('00000000-0000-4000-8000-0000000000b5', 'fictif.parametre@example.test', 'Fictif', 'Paramètre', 'member', 'active');
select set_config('app.name', 'eb', true),
       set_config('app.actor_user_id', '00000000-0000-4000-8000-0000000000b5', true),
       set_config('app.reason', 'Paramètres (test)', true);

-- 1. L'EB modifie ; le journal garde l'avant, l'après, l'auteur et la raison ----------------------
set local role eb_api;
do $$
begin
  insert into bureau.settings (module, key, value, updated_by) values
    ('seances', 'message_scan_non_inscrit', '"Texte réglé"', '00000000-0000-4000-8000-0000000000b5'),
    ('seances', 'cle_interne_test', '"Interne"', '00000000-0000-4000-8000-0000000000b5')
  on conflict (module, key) do update set value = excluded.value, updated_by = excluded.updated_by;
  if not exists (
    select 1 from bureau.audit_log
    where table_name = 'settings' and row_id = 'seances:message_scan_non_inscrit' and action = 'update'
      and actor_user_id = '00000000-0000-4000-8000-0000000000b5' and reason = 'Paramètres (test)'
      and before ->> 'value' like 'Tu n''es pas inscrit(e)%' and after ->> 'value' = 'Texte réglé'
  ) then
    raise exception 'ECHEC modification d''un paramètre absente du journal';
  end if;
  raise notice 'OK paramètre modifié par eb_api, tracé au journal';
end
$$;
reset role;

-- 2. L'EM lit les deux messages, à jour, et rien d'autre ------------------------------------------
set local role em_api;
do $$
begin
  if (select array_agg(module || '.' || key order by key) from bureau.v_parametres_em where module = 'seances')
     is distinct from array['seances.message_scan_non_inscrit', 'seances.message_seance_complete'] then
    raise exception 'ECHEC em_api ne voit pas exactement les deux messages';
  end if;
  if (select value #>> '{}' from bureau.v_parametres_em where key = 'message_scan_non_inscrit') <> 'Texte réglé' then
    raise exception 'ECHEC em_api ne lit pas la valeur à jour';
  end if;
  raise notice 'OK em_api lit les deux messages, pas les paramètres internes';

  begin
    perform 1 from bureau.settings limit 1;
    raise exception 'ECHEC em_api lit bureau.settings';
  exception when insufficient_privilege then null;
  end;
  begin
    update bureau.v_parametres_em set value = '"x"';
    raise exception 'ECHEC em_api écrit par la vue';
  exception when insufficient_privilege then null;
  end;
  raise notice 'OK em_api ne lit pas la table et n''écrit rien';
end
$$;
reset role;

do $$
begin
  if has_table_privilege('anon', 'bureau.v_parametres_em', 'select')
     or has_table_privilege('authenticated', 'bureau.v_parametres_em', 'select') then
    raise exception 'ECHEC anon ou authenticated lit la vue';
  end if;
  raise notice 'OK aucun droit pour anon et authenticated';
end
$$;

rollback;
