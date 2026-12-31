-- Vérification de la migration 202612312000_vitrine_commissions.sql (EB-024).
-- À lancer après la migration, avec postgres :
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202612312000_vitrine_commissions_test.sql
-- Tout se passe dans une transaction annulée : aucune donnée ne reste. Données fictives.
-- Le mode des vues et l'absence de tout autre droit d'em_api sont vérifiés par
-- 202612291800_vues_em_api_test.sql.

begin;

grant em_api, eb_api to current_user with inherit false, set true;

do $$
begin
  if has_table_privilege('eb_api', 'bureau.commission_showcases', 'delete') then
    raise exception 'ECHEC eb_api peut supprimer une vitrine';
  end if;
  if (select array_agg(column_name::text order by ordinal_position) from information_schema.columns
      where table_schema = 'bureau' and table_name = 'v_objectifs_commissions')
     is distinct from array['id', 'commission_id', 'year', 'title', 'status'] then
    raise exception 'ECHEC v_objectifs_commissions montre autre chose que l''objectif et son état';
  end if;
  raise notice 'OK droits d''eb_api et colonnes de la vue';
end
$$;

insert into public.users (id, email, first_name, last_name, role, status) values
  ('00000000-0000-4000-8000-0000000000e1', 'fictif.vitrine@example.test', 'Fictif', 'Vitrine', 'member', 'active');
insert into public.commissions (id, name, kind, status) values
  ('00000000-0000-4000-8000-0000000000e2', 'Commission active fictive', 'commission', 'active'),
  ('00000000-0000-4000-8000-0000000000e3', 'Commission archivée fictive', 'commission', 'archived');

select set_config('app.name', 'eb', true),
       set_config('app.actor_user_id', '00000000-0000-4000-8000-0000000000e1', true),
       set_config('app.reason', 'Raison fictive', true);

-- 1. L'EB écrit ; contenu contrôlé ; journal ------------------------------------------------------
set local role eb_api;
do $$
declare
  v_active constant uuid := '00000000-0000-4000-8000-0000000000e2';
  v_archivee constant uuid := '00000000-0000-4000-8000-0000000000e3';
begin
  begin
    insert into bureau.commission_showcases (commission_id, activities) values (v_active, '  ');
    raise exception 'ECHEC texte blanc accepté';
  exception when check_violation then null;
  end;
  begin
    insert into bureau.commission_showcases (commission_id, media) values (v_active, '{}');
    raise exception 'ECHEC médias acceptés sans être une liste';
  exception when check_violation then null;
  end;
  insert into bureau.commission_showcases (commission_id, activities) values
    (v_active, 'Activités fictives'), (v_archivee, 'Activités fictives');
  insert into bureau.commission_objectives (commission_id, year, title) values
    (v_active, 2098, 'Objectif fictif'), (v_archivee, 2098, 'Objectif fictif');
  if not exists (
    select 1 from bureau.audit_log
    where table_name = 'commission_showcases' and row_id = v_active::text
      and actor_user_id = '00000000-0000-4000-8000-0000000000e1' and reason = 'Raison fictive'
  ) then
    raise exception 'ECHEC vitrine absente du journal';
  end if;
  raise notice 'OK vitrine contrôlée et tracée au journal';
end
$$;
reset role;

-- 2. L'EM lit les vues, jamais les tables ---------------------------------------------------------
set local role em_api;
do $$
declare
  v_table text;
begin
  if (select array_agg(commission_id) from bureau.v_vitrines_commissions where activities = 'Activités fictives')
       is distinct from array['00000000-0000-4000-8000-0000000000e2'::uuid]
     or (select array_agg(commission_id) from bureau.v_objectifs_commissions where year = 2098 and status = 'open')
       is distinct from array['00000000-0000-4000-8000-0000000000e2'::uuid] then
    raise exception 'ECHEC em_api doit lire la vitrine et les objectifs de la commission active, et d''elle seule';
  end if;
  foreach v_table in array array['commission_showcases', 'commission_objectives'] loop
    begin
      execute format('select 1 from bureau.%I limit 1', v_table);
      raise exception 'ECHEC em_api lit bureau.%', v_table;
    exception when insufficient_privilege then null;
    end;
  end loop;
  begin
    update bureau.v_objectifs_commissions set title = 'x';
    raise exception 'ECHEC em_api écrit par la vue';
  exception when insufficient_privilege or object_not_in_prerequisite_state then null;
  end;
  raise notice 'OK em_api lit les deux vues, et rien d''autre';
end
$$;
reset role;

rollback;
