-- Vérification de la migration 202612291800_vues_em_api.sql.
-- À lancer après la migration, en local ou en dev, avec postgres :
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202612291800_vues_em_api_test.sql
-- Tout se passe dans une transaction annulée : ni donnée ni droit ne reste.
-- Données fictives uniquement (domaine example.test).

begin;

-- Sur Supabase, postgres n'est pas superutilisateur : il lui faut l'option SET pour prendre
-- l'identité des rôles testés. Annulé par le rollback final.
grant em_api to current_user with inherit false, set true;
grant eb_api to current_user with inherit false, set true;

create temporary table t_vues_em on commit drop as
select v::regclass as vue
from unnest(array[
  'tresorerie.v_situation_membre', 'tresorerie.v_mois_dus',
  'tresorerie.v_historique_cotisations', 'bureau.v_public_bureau',
  -- Ajoutée par 202612302200_parametres_em.sql (EB-015).
  'bureau.v_parametres_em',
  -- Ajoutée par 202612311500_annulations_seances.sql (EB-025).
  'bureau.v_annulations_seances',
  -- Ajoutées par 202612312000_vitrine_commissions.sql (EB-024).
  'bureau.v_vitrines_commissions', 'bureau.v_objectifs_commissions',
  -- Ajoutée par 202701010000_demandes_invitation.sql (EB-112).
  'bureau.v_refus_invitations']) v;

-- 1. Mode des vues et propriétaire -----------------------------------------------------
do $$
declare
  v text;
begin
  select string_agg(vue::text, ', ') into v
  from t_vues_em join pg_class c on c.oid = vue
  where not coalesce(c.reloptions @> array['security_invoker=false'], false)
     or pg_get_userbyid(c.relowner) <> 'postgres';
  if v is not null then raise exception 'ECHEC pas en security_invoker = false, ou pas à postgres : %', v; end if;

  select string_agg(c.oid::regclass::text, ', ') into v
  from pg_class c join pg_namespace n on n.oid = c.relnamespace
  where n.nspname in ('bureau', 'tresorerie') and c.relkind = 'v'
    and c.oid not in (select vue from t_vues_em)
    and not coalesce(c.reloptions @> array['security_invoker=true'], false);
  if v is not null then raise exception 'ECHEC autres vues sans security_invoker = true : %', v; end if;
  raise notice 'OK 8 vues en security_invoker = false (propriétaire postgres), toutes les autres en true';
end
$$;

-- 2. Droits d'em_api : exactement SELECT sur les 8 vues --------------------------------
do $$
declare
  v text;
begin
  select string_agg(c.oid::regclass || ' ' || p, ', ') into v
  from pg_class c
  join pg_namespace n on n.oid = c.relnamespace
  cross join unnest(array['select', 'insert', 'update', 'delete', 'truncate', 'references', 'trigger']) p
  where n.nspname in ('bureau', 'tresorerie') and c.relkind in ('r', 'p', 'v', 'm', 'f')
    and has_table_privilege('em_api', c.oid, p)
        <> (p = 'select' and c.oid in (select vue from t_vues_em));
  if v is not null then raise exception 'ECHEC droits d''em_api inattendus ou manquants : %', v; end if;

  -- Un droit posé sur une colonne n'apparaît pas au niveau de la table.
  select string_agg(c.oid::regclass::text, ', ') into v
  from pg_class c join pg_namespace n on n.oid = c.relnamespace
  where n.nspname in ('bureau', 'tresorerie') and c.relkind in ('r', 'p', 'v', 'm', 'f')
    and c.oid not in (select vue from t_vues_em)
    and has_any_column_privilege('em_api', c.oid, 'select, insert, update, references');
  if v is not null then raise exception 'ECHEC droits d''em_api sur des colonnes : %', v; end if;

  select string_agg(c.oid::regclass::text, ', ') into v
  from pg_class c join pg_namespace n on n.oid = c.relnamespace
  where n.nspname in ('bureau', 'tresorerie')
    -- case : has_sequence_privilege échoue sur ce qui n'est pas une séquence.
    and case when c.relkind = 'S' then has_sequence_privilege('em_api', c.oid, 'usage, select, update') else false end;
  if v is not null then raise exception 'ECHEC droits d''em_api sur des séquences : %', v; end if;

  select string_agg(p.oid::regprocedure::text, ', ') into v
  from pg_proc p join pg_namespace n on n.oid = p.pronamespace
  where n.nspname in ('bureau', 'tresorerie')
    and has_function_privilege('em_api', p.oid, 'execute')
        <> (p.oid = 'bureau.today_paris()'::regprocedure);
  if v is not null then raise exception 'ECHEC droits d''em_api sur les fonctions : %', v; end if;

  if has_schema_privilege('em_api', 'bureau', 'create') or has_schema_privilege('em_api', 'tresorerie', 'create') then
    raise exception 'ECHEC em_api peut créer des objets dans bureau ou tresorerie';
  end if;
  raise notice 'OK em_api : SELECT sur les 8 vues, EXECUTE sur bureau.today_paris(), rien d''autre';
end
$$;

-- 3. anon, authenticated et public : aucun droit ; eb_api lit toujours les 8 vues --------
do $$
declare
  v text;
begin
  select string_agg(vue || ' ' || r.rolname || ' ' || p, ', ') into v
  from t_vues_em
  cross join (select rolname from pg_roles where rolname in ('anon', 'authenticated')) r
  cross join unnest(array['select', 'insert', 'update', 'delete', 'truncate', 'references', 'trigger']) p
  where has_table_privilege(r.rolname, vue, p);
  if v is not null then raise exception 'ECHEC droits ouverts : %', v; end if;

  select string_agg(vue || ' ' || a.privilege_type, ', ') into v
  from t_vues_em join pg_class c on c.oid = vue
  cross join lateral aclexplode(c.relacl) a
  where a.grantee = 0;
  if v is not null then raise exception 'ECHEC droits ouverts à public : %', v; end if;

  select string_agg(vue::text, ', ') into v
  from t_vues_em where not has_table_privilege('eb_api', vue, 'select');
  if v is not null then raise exception 'ECHEC eb_api ne lit plus : %', v; end if;
  raise notice 'OK aucun droit pour anon, authenticated ni public ; eb_api lit toujours les 8 vues';
end
$$;

-- Données fictives ---------------------------------------------------------------------
insert into public.users (id, email, first_name, last_name, role, status) values
  ('00000000-0000-4000-8000-000000001081', 'eb108.a@example.test', 'Alice', 'Test', 'member', 'active'),
  ('00000000-0000-4000-8000-000000001082', 'eb108.b@example.test', 'Bob', 'Test', 'member', 'active'),
  ('00000000-0000-4000-8000-000000001083', 'eb108.c@example.test', 'Chloe', 'Test', 'member', 'active'),
  ('00000000-0000-4000-8000-000000001084', 'eb108.d@example.test', 'David', 'Test', 'member', 'active'),
  ('00000000-0000-4000-8000-000000001085', 'eb108.e@example.test', 'Emma', 'Test', 'member', 'active'),
  ('00000000-0000-4000-8000-000000001086', 'eb108.f@example.test', 'Farid', 'Test', 'member', 'suspended');
select set_config('app.actor_user_id', '00000000-0000-4000-8000-000000001081', true);
select set_config('app.name', 'eb', true);
select set_config('app.reason', 'Test EB-108', true);

insert into bureau.roles (id, code, name, public_title) values
  ('00000000-0000-4000-8000-000000001091', 'test_eb108', 'Rôle public (test EB-108)', 'Fonction test'),
  ('00000000-0000-4000-8000-000000001092', 'test_eb108_interne', 'Rôle interne (test EB-108)', null);

-- a : en cours ; b : terminé hier ; c : retiré ; d : commence demain ; e : rôle sans fonction
-- publique ; f : en cours, mais membre suspendu.
insert into bureau.role_assignments
  (role_id, user_id, starts_on, ends_on, assigned_by, reason, ended_at, ended_by, end_reason)
select x.role_id::uuid, x.user_id::uuid, bureau.today_paris() + x.debut, bureau.today_paris() + x.fin,
       '00000000-0000-4000-8000-000000001081', 'Test EB-108', x.retrait,
       case when x.retrait is not null then '00000000-0000-4000-8000-000000001081'::uuid end,
       case when x.retrait is not null then 'Fin de mandat (test)' end
from (values
  ('00000000-0000-4000-8000-000000001091', '00000000-0000-4000-8000-000000001081', -30, null::int, null::timestamptz),
  ('00000000-0000-4000-8000-000000001091', '00000000-0000-4000-8000-000000001082', -30, -1, null),
  ('00000000-0000-4000-8000-000000001091', '00000000-0000-4000-8000-000000001083', -30, null, now() - interval '1 minute'),
  ('00000000-0000-4000-8000-000000001091', '00000000-0000-4000-8000-000000001084', 1, null, null),
  ('00000000-0000-4000-8000-000000001092', '00000000-0000-4000-8000-000000001085', -30, null, null),
  ('00000000-0000-4000-8000-000000001091', '00000000-0000-4000-8000-000000001086', -30, null, null)
) as x (role_id, user_id, debut, fin, retrait);

-- Exercice lointain : ne gêne pas les données déjà présentes en dev.
insert into tresorerie.exercice (annee) values (2098);
insert into tresorerie.compte_tresorerie (id, type, libelle) values
  ('00000000-0000-4000-8000-0000000010a1', 'stripe', 'Stripe (test EB-108)');
insert into tresorerie.grille_tarifaire (id, statut_cotisant, montant_brut, valable_du, valable_au) values
  ('00000000-0000-4000-8000-0000000010d1', 'membre', 10.00, '2098-01-01', '2098-12-31');
insert into tresorerie.echeance (user_id, exercice, mois, statut_cotisant, tarif_id, montant_du)
select '00000000-0000-4000-8000-000000001081', 2098, m, 'membre', '00000000-0000-4000-8000-0000000010d1', 10.00
from unnest(array['2098-01-01', '2098-02-01']::date[]) m;
insert into tresorerie.paiement (id, type_recette, source, statut, compte_id, user_id, date_paiement, montant_brut, frais) values
  ('00000000-0000-4000-8000-0000000010e1', 'cotisation', 'stripe', 'rattache', '00000000-0000-4000-8000-0000000010a1',
   '00000000-0000-4000-8000-000000001081', now(), 15.00, 0.40);

-- 4. v_public_bureau : seulement les rôles en cours, comme v_active_role_assignments -------
do $$
begin
  if (select array_agg(user_id) from bureau.v_public_bureau where public_title = 'Fonction test')
     is distinct from array['00000000-0000-4000-8000-000000001081'::uuid] then
    raise exception 'ECHEC v_public_bureau : seul le rôle en cours, public, d''un membre actif doit sortir';
  end if;
  -- Même résultat que la définition qui passe par v_active_role_assignments, sur toute la base.
  if exists (
    with par_vue as (
      select u.id, u.first_name, u.last_name, u.avatar_url, r.public_title
      from bureau.v_active_role_assignments ra
      join bureau.roles r on r.id = ra.role_id
      join public.users u on u.id = ra.user_id
      where r.public_title is not null and u.status = 'active'
    )
    (select * from par_vue except all select * from bureau.v_public_bureau)
    union all
    (select * from bureau.v_public_bureau except all select * from par_vue)
  ) then
    raise exception 'ECHEC v_public_bureau et v_active_role_assignments ne donnent plus le même « en cours »';
  end if;
  raise notice 'OK v_public_bureau : rôles terminés, retirés, futurs, internes et membres suspendus exclus';
end
$$;

-- 5. Lecture réelle en tant qu'em_api ---------------------------------------------------
set local role em_api;
do $$
declare
  c_alice constant uuid := '00000000-0000-4000-8000-000000001081';
begin
  if (select solde from tresorerie.v_situation_membre where user_id = c_alice) is distinct from 5.00 then
    raise exception 'ECHEC em_api, v_situation_membre : solde attendu 5';
  end if;
  if (select array_agg(reste_du) from tresorerie.v_mois_dus where user_id = c_alice) is distinct from array[5.00] then
    raise exception 'ECHEC em_api, v_mois_dus : un seul mois attendu, reste 5';
  end if;
  if (select jsonb_array_length(mois_couverts) from tresorerie.v_historique_cotisations where user_id = c_alice)
     is distinct from 2 then
    raise exception 'ECHEC em_api, v_historique_cotisations : 2 mois couverts attendus';
  end if;
  if (select public_title from bureau.v_public_bureau where user_id = c_alice) is distinct from 'Fonction test' then
    raise exception 'ECHEC em_api, v_public_bureau : fonction attendue';
  end if;
  raise notice 'OK em_api lit réellement les 4 vues';
end
$$;

-- 6. Refus réels en tant qu'em_api : chaque table, en lecture et en écriture ----------------
do $$
declare
  r record;
  v_ordre text;
  n int := 0;
begin
  for r in
    select n.nspname, c.relname,
           (select quote_ident(a.attname) from pg_attribute a
            where a.attrelid = c.oid and a.attnum > 0 and not a.attisdropped and a.attgenerated = '' and a.attidentity = ''
            order by a.attnum limit 1) as col
    from pg_class c join pg_namespace n on n.oid = c.relnamespace
    where n.nspname in ('bureau', 'tresorerie') and c.relkind = 'r'
  loop
    foreach v_ordre in array array[
      format('select 1 from %I.%I limit 1', r.nspname, r.relname),
      format('insert into %I.%I default values', r.nspname, r.relname),
      format('update %I.%I set %s = %s where false', r.nspname, r.relname, r.col, r.col),
      format('delete from %I.%I where false', r.nspname, r.relname)
    ] loop
      begin
        execute v_ordre;
        raise exception 'ECHEC em_api, ordre accepté : %', v_ordre;
      exception when insufficient_privilege then n := n + 1;
      end;
    end loop;
  end loop;
  if n = 0 then raise exception 'ECHEC aucune table testée'; end if;

  begin
    perform 1 from bureau.v_active_role_assignments limit 1;
    raise exception 'ECHEC em_api lit v_active_role_assignments';
  exception when insufficient_privilege then null;
  end;
  begin
    update bureau.v_public_bureau set public_title = public_title where false;
    raise exception 'ECHEC em_api écrit dans v_public_bureau';
  exception when insufficient_privilege or object_not_in_prerequisite_state then null;
  end;
  raise notice 'OK em_api : % lectures et écritures de tables refusées', n;
end
$$;
reset role;

-- 7. L'EB lit toujours, y compris une vue qui s'appuie sur v_situation_membre -------------------
set local role eb_api;
do $$
begin
  if (select cotisation_solde from bureau.v_engagement_indicators
      where user_id = '00000000-0000-4000-8000-000000001081') is distinct from 5.00 then
    raise exception 'ECHEC eb_api, v_engagement_indicators : solde attendu 5';
  end if;
  raise notice 'OK eb_api lit v_engagement_indicators, qui passe par v_situation_membre';

  -- Le trigger check_rights_scope se déclenche toujours, sans droit EXECUTE pour eb_api.
  begin
    insert into bureau.role_assignments (role_id, user_id, commission_id, assigned_by, reason)
    values ('00000000-0000-4000-8000-000000001091', '00000000-0000-4000-8000-000000001082', gen_random_uuid(),
            '00000000-0000-4000-8000-000000001081', 'Test EB-108');
    raise exception 'ECHEC commission acceptée sur un rôle global';
  exception
    when insufficient_privilege then raise;
    when others then
      if sqlerrm like 'ECHEC%' then raise; end if;
      raise notice 'OK trigger check_rights_scope actif pour eb_api (%)', sqlerrm;
  end;
end
$$;
reset role;

rollback;
