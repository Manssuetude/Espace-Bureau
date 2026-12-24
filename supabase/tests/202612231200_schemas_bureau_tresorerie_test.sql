-- Vérification de la migration 202612231200_schemas_bureau_tresorerie.sql.
-- À lancer après la migration, sur une base de dev ou locale :
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202612231200_schemas_bureau_tresorerie_test.sql
-- Tout se passe dans une transaction annulée : aucune donnée ne reste.
-- Données fictives uniquement (domaine example.test).

begin;

-- 1. RLS activée sur chaque table bureau et tresorerie ------------------------
do $$
declare
  v_sans_rls text;
begin
  select string_agg(n.nspname || '.' || c.relname, ', ') into v_sans_rls
  from pg_class c join pg_namespace n on n.oid = c.relnamespace
  where n.nspname in ('bureau', 'tresorerie') and c.relkind = 'r' and not c.relrowsecurity;
  if v_sans_rls is not null then
    raise exception 'ECHEC tables sans RLS : %', v_sans_rls;
  end if;
  raise notice 'OK RLS activée sur toutes les tables bureau et tresorerie';
end
$$;

-- 2. Aucun droit pour anon et authenticated ----------------------------------
do $$
declare
  v_droits text;
begin
  select string_agg(table_schema || '.' || table_name || ' ' || grantee, ', ') into v_droits
  from information_schema.role_table_grants
  where table_schema in ('bureau', 'tresorerie') and grantee in ('anon', 'authenticated', 'PUBLIC');
  if v_droits is not null then
    raise exception 'ECHEC droits ouverts : %', v_droits;
  end if;
  raise notice 'OK aucun droit pour public, anon et authenticated';
end
$$;

-- Données fictives -------------------------------------------------------------
insert into public.users (id, email, first_name, last_name, role, status) values
  ('00000000-0000-4000-8000-000000000001', 'tresoriere@example.test', 'Alice', 'Test', 'member', 'active'),
  ('00000000-0000-4000-8000-000000000002', 'membre@example.test', 'Bob', 'Test', 'member', 'active');
insert into public.commissions (id, name, kind) values
  ('00000000-0000-4000-8000-0000000000c1', 'Bureau (test)', 'bureau');

select set_config('app.actor_user_id', '00000000-0000-4000-8000-000000000001', true);
select set_config('app.name', 'eb', true);

insert into tresorerie.exercice (annee) values (2026), (2027);
insert into tresorerie.compte_tresorerie (id, type, libelle) values
  ('00000000-0000-4000-8000-0000000000a1', 'stripe', 'Stripe (test)');
insert into tresorerie.nature (id, code, libelle, sens) values
  ('00000000-0000-4000-8000-0000000000b1', 'location', 'Location de salle', 'sortie');
insert into tresorerie.grille_tarifaire (id, statut_cotisant, montant_brut, valable_du) values
  ('00000000-0000-4000-8000-0000000000d1', 'membre', 10.00, '2026-01-01');

-- 3. Trigger d'audit : auteur, app, action, après --------------------------------
do $$
declare
  v record;
begin
  select * into v from bureau.audit_log
  where schema_name = 'tresorerie' and table_name = 'compte_tresorerie' and action = 'insert';
  if v.actor_user_id <> '00000000-0000-4000-8000-000000000001' or v.app <> 'eb'
     or v.after ->> 'libelle' <> 'Stripe (test)' or v.row_id <> '00000000-0000-4000-8000-0000000000a1' then
    raise exception 'ECHEC audit insert : %', row_to_json(v);
  end if;
  if not exists (select 1 from bureau.audit_log where table_name = 'exercice' and row_id = '2026') then
    raise exception 'ECHEC audit clé annee';
  end if;
  if not exists (
    select 1 from bureau.audit_log
    where schema_name = 'public' and table_name = 'users'
      and target_user_id = '00000000-0000-4000-8000-000000000002' and not (after ? 'password_hash')
  ) then
    raise exception 'ECHEC audit public.users';
  end if;
  raise notice 'OK audit insert (auteur, app, clé, membre concerné, sans password_hash)';
end
$$;

-- 4. Motif obligatoire pour modifier une table tresorerie ------------------------
do $$
begin
  perform set_config('app.reason', '', true);
  begin
    update tresorerie.compte_tresorerie set libelle = 'Stripe modifié' where id = '00000000-0000-4000-8000-0000000000a1';
    raise exception 'ECHEC modification sans motif acceptée';
  exception when raise_exception then
    if sqlerrm <> 'motif_obligatoire' then raise; end if;
  end;
  perform set_config('app.reason', 'Correction du libellé (test)', true);
  update tresorerie.compte_tresorerie set libelle = 'Stripe modifié' where id = '00000000-0000-4000-8000-0000000000a1';
  if not exists (
    select 1 from bureau.audit_log
    where table_name = 'compte_tresorerie' and action = 'update'
      and reason = 'Correction du libellé (test)'
      and before ->> 'libelle' = 'Stripe (test)' and after ->> 'libelle' = 'Stripe modifié'
  ) then
    raise exception 'ECHEC audit update (avant, après, motif)';
  end if;
  raise notice 'OK motif obligatoire, audit avant/après/motif';
end
$$;

-- 5. DELETE refusé sur une table financière -------------------------------------
do $$
begin
  begin
    delete from tresorerie.compte_tresorerie where id = '00000000-0000-4000-8000-0000000000a1';
    raise exception 'ECHEC suppression acceptée';
  exception when raise_exception then
    if sqlerrm <> 'suppression_interdite' then raise; end if;
  end;
  raise notice 'OK suppression refusée';
end
$$;

-- 6. Écriture refusée sur un exercice clôturé -----------------------------------
do $$
begin
  perform set_config('app.reason', 'Clôture 2026 (test)', true);
  update tresorerie.exercice set est_cloture = true, cloture_le = now() where annee = 2026;
  begin
    insert into tresorerie.mouvement (exercice, type, compte_id, date_operation, mois_rattachement, sens, montant, libelle, nature_id, commission_id)
    values (2026, 'depense', '00000000-0000-4000-8000-0000000000a1', '2026-12-10', '2026-12-01', 'sortie', 12.00, 'Dépense test', '00000000-0000-4000-8000-0000000000b1', '00000000-0000-4000-8000-0000000000c1');
    raise exception 'ECHEC écriture sur exercice clôturé acceptée';
  exception when raise_exception then
    if sqlerrm <> 'exercice_cloture' then raise; end if;
  end;
  begin
    insert into tresorerie.frais_bancaire (compte_id, exercice, date_operation, mois_rattachement, montant, libelle)
    values ('00000000-0000-4000-8000-0000000000a1', 2026, '2026-12-10', '2026-12-01', 2.00, 'Frais test');
    raise exception 'ECHEC frais sur exercice clôturé acceptés';
  exception when raise_exception then
    if sqlerrm <> 'exercice_cloture' then raise; end if;
  end;
  -- Un exercice ouvert accepte l'écriture.
  insert into tresorerie.mouvement (exercice, type, compte_id, date_operation, mois_rattachement, sens, montant, libelle, nature_id, commission_id)
  values (2027, 'depense', '00000000-0000-4000-8000-0000000000a1', '2027-01-10', '2027-01-01', 'sortie', 12.00, 'Dépense test', '00000000-0000-4000-8000-0000000000b1', '00000000-0000-4000-8000-0000000000c1');
  raise notice 'OK écriture refusée sur exercice clôturé, acceptée sur exercice ouvert';
end
$$;

-- 7. Dépense sans commission refusée, recette sans commission acceptée ----------
do $$
begin
  begin
    insert into tresorerie.mouvement (exercice, type, compte_id, date_operation, mois_rattachement, sens, montant, libelle, nature_id)
    values (2027, 'depense', '00000000-0000-4000-8000-0000000000a1', '2027-01-10', '2027-01-01', 'sortie', 5.00, 'Sans commission', '00000000-0000-4000-8000-0000000000b1');
    raise exception 'ECHEC dépense sans commission acceptée';
  exception when check_violation then
    null;
  end;
  insert into tresorerie.mouvement (exercice, type, compte_id, date_operation, mois_rattachement, sens, montant, libelle, nature_id)
  values (2027, 'recette', '00000000-0000-4000-8000-0000000000a1', '2027-01-10', '2027-01-01', 'entree', 5.00, 'Don test', '00000000-0000-4000-8000-0000000000b1');
  raise notice 'OK commission obligatoire pour une dépense seulement';
end
$$;

-- 8. Répartition des paiements, exemple de RG-04 ---------------------------------
-- Dû janvier, février, mars à 10 € ; paiement de 15 € : janvier payé,
-- février partiel (5 €), mars dû ; solde 15 €.
do $$
declare
  v_solde numeric;
  v_fev numeric;
  v_couverts jsonb;
begin
  insert into tresorerie.echeance (user_id, exercice, mois, statut_cotisant, tarif_id, montant_du)
  select '00000000-0000-4000-8000-000000000002', 2026, m, 'membre', '00000000-0000-4000-8000-0000000000d1', 10.00
  from unnest(array['2026-01-01', '2026-02-01', '2026-03-01']::date[]) m;
  insert into tresorerie.paiement (id, type_recette, source, statut, compte_id, user_id, date_paiement, montant_brut, frais)
  values ('00000000-0000-4000-8000-0000000000e1', 'cotisation', 'stripe', 'rattache', '00000000-0000-4000-8000-0000000000a1',
          '00000000-0000-4000-8000-000000000002', '2026-03-03 10:00+01', 15.00, 0.40);

  select solde into v_solde from tresorerie.v_situation_membre where user_id = '00000000-0000-4000-8000-000000000002';
  select reste_du into v_fev from tresorerie.v_mois_dus where user_id = '00000000-0000-4000-8000-000000000002' and mois = '2026-02-01';
  select mois_couverts into v_couverts from tresorerie.v_historique_cotisations where paiement_id = '00000000-0000-4000-8000-0000000000e1';

  if v_solde <> 15.00 or v_fev <> 5.00
     or (select count(*) from tresorerie.v_mois_dus where user_id = '00000000-0000-4000-8000-000000000002') <> 2
     or v_couverts <> '[{"mois": "2026-01-01", "montant": 10.00}, {"mois": "2026-02-01", "montant": 5.00}]'::jsonb then
    raise exception 'ECHEC RG-04 : solde %, reste février %, couverts %', v_solde, v_fev, v_couverts;
  end if;
  if (select etat from tresorerie.v_situation_membre where user_id = '00000000-0000-4000-8000-000000000002') <> 'en_retard' then
    raise exception 'ECHEC état en retard';
  end if;
  raise notice 'OK répartition RG-04 (solde 15, février 5 restant, mois couverts)';
end
$$;

-- 9. Journal d'audit immuable ------------------------------------------------------
do $$
begin
  begin
    delete from bureau.audit_log;
    raise exception 'ECHEC suppression du journal acceptée';
  exception when raise_exception then
    if sqlerrm <> 'audit_log_immuable' then raise; end if;
  end;
  raise notice 'OK journal d''audit immuable';
end
$$;

rollback;
