-- =============================================================================
-- EB-004, EB-007, EB-012 : création des schémas bureau et tresorerie
-- =============================================================================
-- Référence : docs/schema-workspace/ (README.md, dictionnaire.csv,
-- qui_ecrit_quoi.csv, valeurs.csv). Décision : docs/decisions/0011-audit-et-acces-em.md.
--
-- Prérequis : la migration Alembic de l'Espace Membre (schéma v2) est passée.
-- Cette migration ne modifie aucune table de public : elle y pose seulement
-- les triggers d'audit de users, commission_members, session_attendances et
-- guest_decisions.
--
-- Ordre : 1. btree_gist  2. schémas  3. droits retirés  4. types  5. tables
-- 6. clés étrangères croisées  7. fonctions et triggers  8. garde-fous
-- financiers  9. vues  10. droits retirés (contrôle final)
-- =============================================================================

begin;

-- -----------------------------------------------------------------------------
-- 1. Extension btree_gist (EXCLUDE « pas de chevauchement de périodes »)
-- -----------------------------------------------------------------------------
create schema if not exists extensions;
create extension if not exists btree_gist with schema extensions;

-- -----------------------------------------------------------------------------
-- 2. Schémas
-- -----------------------------------------------------------------------------
create schema bureau;
create schema tresorerie;

comment on schema bureau is 'Espace Bureau : comptes Google, rôles, droits, audit, paramètres, engagement, tâches.';
comment on schema tresorerie is 'Espace Bureau : module trésorerie (cotisations, paiements, mouvements, budgets).';

-- -----------------------------------------------------------------------------
-- 3. Droits retirés à public, anon et authenticated
-- -----------------------------------------------------------------------------
-- Les apps passent par leur API, connectée avec le rôle postgres. Aucun accès
-- direct pour les rôles de l'API de données Supabase. Les rôles anon et
-- authenticated n'existent que sur Supabase : on les teste avant d'agir.
revoke all on schema bureau, tresorerie from public;
alter default privileges in schema bureau revoke all on tables from public;
alter default privileges in schema tresorerie revoke all on tables from public;
alter default privileges in schema bureau revoke all on functions from public;
alter default privileges in schema tresorerie revoke all on functions from public;

do $$
declare
  r text;
begin
  foreach r in array array['anon', 'authenticated'] loop
    if exists (select 1 from pg_roles where rolname = r) then
      execute format('revoke all on schema bureau, tresorerie from %I', r);
      execute format('alter default privileges in schema bureau revoke all on tables from %I', r);
      execute format('alter default privileges in schema tresorerie revoke all on tables from %I', r);
      execute format('alter default privileges in schema bureau revoke all on sequences from %I', r);
      execute format('alter default privileges in schema tresorerie revoke all on sequences from %I', r);
      execute format('alter default privileges in schema bureau revoke all on functions from %I', r);
      execute format('alter default privileges in schema tresorerie revoke all on functions from %I', r);
    end if;
  end loop;
end
$$;

-- -----------------------------------------------------------------------------
-- 4. Types énumérés de tresorerie (seulement ceux utilisés par une colonne)
-- -----------------------------------------------------------------------------
create type tresorerie.statut_cotisant_t as enum ('membre', 'bureau', 'cd', 'cd_plus');
create type tresorerie.motif_fin_statut_t as enum ('changement_statut', 'suspension', 'depart');
create type tresorerie.type_recette_t as enum ('cotisation', 'don', 'subvention', 'partenariat', 'autre', 'billetterie');
create type tresorerie.source_paiement_t as enum ('stripe', 'virement', 'autre');
create type tresorerie.statut_paiement_t as enum ('en_attente', 'rattache', 'rembourse', 'annule');
create type tresorerie.sens_t as enum ('entree', 'sortie');
create type tresorerie.type_tiers_t as enum ('donateur', 'financeur', 'partenaire', 'fournisseur', 'autre');
create type tresorerie.type_financement_t as enum ('subvention', 'partenariat', 'mecenat');
create type tresorerie.statut_financement_t as enum ('demande', 'accorde', 'verse', 'justifie', 'refuse');
create type tresorerie.type_budget_t as enum ('recurrent', 'ponctuel');
create type tresorerie.statut_demande_t as enum ('soumise', 'acceptee', 'partielle', 'refusee');
create type tresorerie.frequence_t as enum ('mensuelle', 'bimestrielle', 'trimestrielle', 'annuelle', 'unique');
create type tresorerie.type_relance_t as enum ('automatique', 'manuelle');
create type tresorerie.statut_envoi_t as enum ('envoye', 'echec');
create type tresorerie.origine_mouvement_t as enum ('saisie', 'paiement', 'frais_stripe', 'versement_stripe', 'depense_recurrente', 'reprise');
create type tresorerie.type_mouvement_t as enum ('recette', 'depense', 'transfert');
create type tresorerie.statut_mouvement_t as enum ('prevue', 'payee');
create type tresorerie.type_compte_t as enum ('stripe', 'fonds_tresoriere', 'banque');
create type tresorerie.methode_rattachement_t as enum ('lien_personnel', 'email', 'manuel');
create type tresorerie.statut_avance_t as enum ('a_rembourser', 'rembourse');
create type tresorerie.statut_dossier_t as enum ('ouvert', 'regle', 'perte');
create type tresorerie.mode_attribution_t as enum ('meme_responsable', 'repartition', 'manuel');
create type tresorerie.type_action_t as enum ('appel', 'message', 'promesse', 'remarque');

-- -----------------------------------------------------------------------------
-- 5. Tables
-- -----------------------------------------------------------------------------
-- Règle commune (README §2) : created_at et updated_at sur chaque table, sauf
-- bureau.audit_log (journal en ajout seul, horodaté par « at »).
-- « Date du jour » calculée en Europe/Paris (AGENTS.md, règle 4).

-- 5.1 Schéma bureau ----------------------------------------------------------

create table bureau.google_accounts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null unique references public.users (id),
  workspace_email text not null unique
    constraint google_accounts_workspace_email_domain check (lower(workspace_email) like '%@manssuetude.com'),
  google_sub text unique,
  is_admin boolean not null default false,
  is_active boolean not null default true,
  last_login_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  created_by uuid references public.users (id) on delete restrict
);
comment on table bureau.google_accounts is 'Lien compte @manssuetude.com et fiche membre (connexion Google).';

create table bureau.roles (
  id uuid primary key default gen_random_uuid(),
  name text not null unique,
  description text,
  public_title text,
  google_group_email text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  created_by uuid references public.users (id) on delete restrict
);
comment on table bureau.roles is 'Rôles définis par l''admin.';
comment on column bureau.roles.public_title is 'Fonction affichée sur la page Bureau de l''EM.';

create table bureau.role_rights (
  role_id uuid not null references bureau.roles (id) on delete cascade,
  module text not null
    constraint role_rights_module_check check (module in ('socle', 'seances', 'integration', 'secretariat', 'annonces', 'pilotage', 'tresorerie', 'engagement', 'projets')),
  part text not null,
  level text not null default 'none'
    constraint role_rights_level_check check (level in ('none', 'read', 'write')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  primary key (role_id, module, part)
);
comment on table bureau.role_rights is 'Droits d''un rôle par partie de module.';

create table bureau.role_assignments (
  id uuid primary key default gen_random_uuid(),
  role_id uuid not null references bureau.roles (id),
  user_id uuid not null references public.users (id),
  starts_on date not null default ((now() at time zone 'Europe/Paris')::date),
  ends_on date,
  assigned_by uuid not null references public.users (id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table bureau.role_assignments is 'Qui a quel rôle, avec historique. ends_on vide = en cours.';

create table bureau.one_off_rights (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users (id),
  module text not null
    constraint one_off_rights_module_check check (module in ('socle', 'seances', 'integration', 'secretariat', 'annonces', 'pilotage', 'tresorerie', 'engagement', 'projets')),
  part text not null,
  level text not null
    constraint one_off_rights_level_check check (level in ('read', 'write')),
  reason text not null,
  granted_by uuid not null references public.users (id),
  starts_at timestamptz not null default now(),
  expires_at timestamptz not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint one_off_rights_period_check check (expires_at > starts_at)
);
comment on table bureau.one_off_rights is 'Droits ponctuels avec date de fin.';

-- Pas de clé étrangère sur actor_user_id et target_user_id : le journal doit
-- survivre à la ligne qu'il décrit (audit d'un DELETE sur public.users).
create table bureau.audit_log (
  id bigint generated always as identity primary key,
  at timestamptz not null default now(),
  actor_user_id uuid,
  app text constraint audit_log_app_check check (app in ('em', 'eb', 'system')),
  action text not null constraint audit_log_action_check check (action in ('insert', 'update', 'delete')),
  schema_name text not null,
  table_name text not null,
  row_id text,
  target_user_id uuid,
  before jsonb,
  after jsonb,
  reason text
);
comment on table bureau.audit_log is 'Journal d''audit unique, alimenté par trigger. En ajout seul.';
comment on column bureau.audit_log.actor_user_id is 'Auteur (public.users.id), lu dans app.actor_user_id. Vide = système.';
comment on column bureau.audit_log.target_user_id is 'Membre concerné (public.users.id).';

create table bureau.settings (
  module text not null,
  key text not null,
  value jsonb not null,
  updated_by uuid references public.users (id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  primary key (module, key)
);
comment on table bureau.settings is 'Paramètres par module.';

create table bureau.google_sync_log (
  id uuid primary key default gen_random_uuid(),
  kind text not null constraint google_sync_log_kind_check check (kind in ('group', 'calendar', 'drive', 'docs')),
  target text not null,
  operation text not null,
  subject_user_id uuid references public.users (id),
  status text not null constraint google_sync_log_status_check check (status in ('ok', 'error', 'retry')),
  error text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table bureau.google_sync_log is 'Journal des synchronisations Google (groupes, agenda, Drive).';

create table bureau.engagement_alerts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users (id),
  alert_type text not null,
  details jsonb,
  status text not null default 'open'
    constraint engagement_alerts_status_check check (status in ('open', 'followed_up', 'closed')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table bureau.engagement_alerts is 'Alertes d''engagement (tâche quotidienne).';

create table bureau.engagement_followups (
  id uuid primary key default gen_random_uuid(),
  alert_id uuid not null references bureau.engagement_alerts (id),
  author_id uuid not null references public.users (id),
  action text not null
    constraint engagement_followups_action_check check (action in ('call', 'message', 'meeting', 'other')),
  note text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table bureau.engagement_followups is 'Relances après une alerte d''engagement.';

create table bureau.member_assessments (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users (id),
  axis text not null
    constraint member_assessments_axis_check check (axis in ('presence', 'dues', 'commissions', 'community')),
  level text not null
    constraint member_assessments_level_check check (level in ('low', 'medium', 'high')),
  comment text,
  author_id uuid not null references public.users (id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table bureau.member_assessments is 'Appréciations du Bureau par axe (historique).';

create table bureau.tasks (
  id uuid primary key default gen_random_uuid(),
  commission_id uuid references public.commissions (id),
  title text not null,
  description text,
  owner_id uuid references public.users (id),
  assignee_ids uuid[] not null default '{}',
  priority text not null default 'normal'
    constraint tasks_priority_check check (priority in ('low', 'normal', 'high')),
  postponed_count integer not null default 0 constraint tasks_postponed_count_check check (postponed_count >= 0),
  status text not null default 'todo'
    constraint tasks_status_check check (status in ('todo', 'in_progress', 'in_validation', 'done')),
  starts_on date,
  due_on date,
  estimate_hours numeric(6, 1) constraint tasks_estimate_hours_check check (estimate_hours >= 0),
  validated_by uuid references public.users (id),
  validated_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  created_by uuid references public.users (id) on delete restrict,
  constraint tasks_due_on_check check (due_on >= starts_on)
);
comment on table bureau.tasks is 'Actions internes du Bureau (outil To-Do, EB-101).';

create table bureau.commission_objectives (
  id uuid primary key default gen_random_uuid(),
  commission_id uuid not null references public.commissions (id),
  year integer not null,
  title text not null,
  status text not null default 'open'
    constraint commission_objectives_status_check check (status in ('open', 'reached', 'missed', 'dropped')),
  review text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  created_by uuid references public.users (id) on delete restrict
);
comment on table bureau.commission_objectives is 'Objectifs de l''année par commission (EB-105).';

-- 5.2 Schéma tresorerie ------------------------------------------------------
-- Montants en numeric(12,2), toujours positifs ; le sens est dans sens ou type.

create table tresorerie.exercice (
  annee integer primary key constraint exercice_annee_check check (annee between 2026 and 2100),
  solde_ouverture numeric(12, 2) not null default 0,
  est_cloture boolean not null default false,
  cloture_le timestamptz,
  cloture_par uuid references public.users (id) on delete restrict,
  commentaire text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table tresorerie.exercice is 'Exercices comptables (année civile). Clôturé = plus aucune écriture.';

create table tresorerie.grille_tarifaire (
  id uuid primary key default gen_random_uuid(),
  statut_cotisant tresorerie.statut_cotisant_t not null,
  montant_brut numeric(12, 2) not null constraint grille_tarifaire_montant_brut_check check (montant_brut > 0),
  valable_du date not null constraint grille_tarifaire_valable_du_check check (valable_du = date_trunc('month', valable_du)::date),
  valable_au date,
  libelle text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  created_by uuid references public.users (id) on delete restrict,
  constraint grille_tarifaire_periode_check check (valable_au >= valable_du),
  constraint grille_tarifaire_sans_chevauchement exclude using gist (
    statut_cotisant with =,
    daterange(valable_du, valable_au, '[]') with &&
  )
);
comment on table tresorerie.grille_tarifaire is 'Montants de cotisation par statut et période (RG-02).';

create table tresorerie.statut_cotisant (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users (id) on delete restrict,
  statut tresorerie.statut_cotisant_t not null,
  du date not null constraint statut_cotisant_du_check check (du = date_trunc('month', du)::date),
  au date,
  motif_fin tresorerie.motif_fin_statut_t,
  cloture_auto boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  created_by uuid references public.users (id) on delete restrict,
  constraint statut_cotisant_periode_check check (au >= du),
  constraint statut_cotisant_motif_fin_check check (au is null or motif_fin is not null),
  constraint statut_cotisant_sans_chevauchement exclude using gist (
    user_id with =,
    daterange(du, au, '[]') with &&
  )
);
comment on table tresorerie.statut_cotisant is 'Statut de cotisant d''un membre dans le temps.';

create table tresorerie.echeance (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users (id) on delete restrict,
  exercice integer not null references tresorerie.exercice (annee),
  mois date not null constraint echeance_mois_check check (mois = date_trunc('month', mois)::date),
  statut_cotisant tresorerie.statut_cotisant_t not null,
  tarif_id uuid not null references tresorerie.grille_tarifaire (id),
  montant_du numeric(12, 2) not null constraint echeance_montant_du_check check (montant_du >= 0),
  est_annulee boolean not null default false,
  motif_annulation text,
  annulee_par uuid references public.users (id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  created_by uuid references public.users (id) on delete restrict,
  constraint echeance_user_mois_key unique (user_id, mois),
  constraint echeance_annulation_check check (
    not est_annulee or (nullif(btrim(motif_annulation), '') is not null and annulee_par is not null)
  )
);
comment on table tresorerie.echeance is 'Montant dû par membre et par mois, figé à la création (RG-02).';

create table tresorerie.paiement (
  id uuid primary key default gen_random_uuid(),
  type_recette tresorerie.type_recette_t not null,
  source tresorerie.source_paiement_t not null,
  statut tresorerie.statut_paiement_t not null default 'en_attente',
  methode_rattachement tresorerie.methode_rattachement_t,
  compte_id uuid not null,
  user_id uuid references public.users (id) on delete restrict,
  tiers_id uuid,
  event_id uuid references public.events (id),
  financement_id uuid,
  ref_externe text unique,
  stripe_payment_link text,
  date_paiement timestamptz not null,
  montant_brut numeric(12, 2) not null constraint paiement_montant_brut_check check (montant_brut > 0),
  frais numeric(12, 2) not null default 0 constraint paiement_frais_check check (frais >= 0),
  montant_net numeric(12, 2) not null generated always as (montant_brut - frais) stored,
  payeur_nom_saisi text,
  payeur_email_saisi text,
  metadata jsonb,
  rattache_par uuid references public.users (id),
  rattache_le timestamptz,
  commentaire text,
  abonnement_id uuid,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  created_by uuid references public.users (id) on delete restrict,
  constraint paiement_cotisation_rattachee_check check (
    statut <> 'rattache' or type_recette <> 'cotisation' or user_id is not null
  )
);
comment on table tresorerie.paiement is 'Encaissements (Stripe, virement). Le solde du membre baisse du brut (RG-03).';

create table tresorerie.compte_tresorerie (
  id uuid primary key default gen_random_uuid(),
  type tresorerie.type_compte_t not null,
  libelle text not null unique,
  detenteur_id uuid references public.users (id),
  solde_ouverture numeric(12, 2) not null default 0,
  est_actif boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table tresorerie.compte_tresorerie is 'Porte-monnaie : Stripe, fonds détenus, banque (RG-08).';

create table tresorerie.mouvement (
  id uuid primary key default gen_random_uuid(),
  exercice integer not null references tresorerie.exercice (annee),
  origine tresorerie.origine_mouvement_t not null default 'saisie',
  type tresorerie.type_mouvement_t not null,
  statut tresorerie.statut_mouvement_t not null default 'payee',
  compte_id uuid references tresorerie.compte_tresorerie (id),
  transfert_id uuid,
  date_operation date not null,
  mois_rattachement date not null
    constraint mouvement_mois_rattachement_check check (mois_rattachement = date_trunc('month', mois_rattachement)::date),
  sens tresorerie.sens_t not null,
  montant numeric(12, 2) not null constraint mouvement_montant_check check (montant > 0),
  libelle text not null,
  nature_id uuid,
  commission_id uuid references public.commissions (id) on delete restrict,
  paiement_id uuid references tresorerie.paiement (id),
  event_id uuid references public.events (id),
  tiers_id uuid,
  depense_recurrente_id uuid,
  paye_par_user_id uuid references public.users (id),
  stripe_payout_id text unique,
  justificatif_path text,
  commentaire text,
  saisi_par uuid references public.users (id),
  est_annule boolean not null default false,
  motif_annulation text,
  seance_id uuid references public.sessions (id),
  date_limite date,
  regle_le date,
  preuve_paiement_path text,
  facture_recue_id uuid,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint mouvement_compte_si_payee_check check (statut <> 'payee' or compte_id is not null),
  constraint mouvement_nature_check check (type = 'transfert' or nature_id is not null),
  constraint mouvement_commission_depense_check check (type <> 'depense' or commission_id is not null),
  constraint mouvement_annulation_check check (not est_annule or nullif(btrim(motif_annulation), '') is not null)
);
comment on table tresorerie.mouvement is 'Tout l''argent qui bouge : recettes, dépenses, transferts.';
comment on column tresorerie.mouvement.commission_id is 'Obligatoire pour une dépense ; ce qui ne relève d''aucune commission est rattaché au Bureau.';

create table tresorerie.nature (
  id uuid primary key default gen_random_uuid(),
  parent_id uuid references tresorerie.nature (id),
  code text not null unique,
  libelle text not null,
  sens tresorerie.sens_t,
  est_active boolean not null default true,
  ordre integer not null default 0,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table tresorerie.nature is 'Natures de dépense et de recette (chargées à la mise en production).';

create table tresorerie.avance_membre (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users (id) on delete restrict,
  mouvement_id uuid not null unique references tresorerie.mouvement (id),
  montant numeric(12, 2) not null constraint avance_membre_montant_check check (montant > 0),
  statut tresorerie.statut_avance_t not null default 'a_rembourser',
  rembourse_le date,
  remboursement_mouvement_id uuid references tresorerie.mouvement (id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  created_by uuid references public.users (id) on delete restrict
);
comment on table tresorerie.avance_membre is 'Avances faites par des membres (RG-10).';

create table tresorerie.depense_recurrente (
  id uuid primary key default gen_random_uuid(),
  libelle text not null,
  nature_id uuid not null references tresorerie.nature (id),
  commission_id uuid references public.commissions (id) on delete set null,
  tiers_id uuid,
  montant numeric(12, 2) not null constraint depense_recurrente_montant_check check (montant > 0),
  frequence tresorerie.frequence_t not null default 'mensuelle',
  jour_echeance integer constraint depense_recurrente_jour_echeance_check check (jour_echeance between 1 and 31),
  compte_id uuid references tresorerie.compte_tresorerie (id),
  date_debut date not null,
  date_fin date,
  est_actif boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  created_by uuid references public.users (id) on delete restrict
);
comment on table tresorerie.depense_recurrente is 'Dépenses récurrentes (loyer, abonnements).';

create table tresorerie.dossier_recouvrement (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users (id) on delete restrict,
  responsable_id uuid references public.users (id),
  ouvert_le date not null,
  montant_ouverture numeric(12, 2) not null constraint dossier_recouvrement_montant_check check (montant_ouverture > 0),
  statut tresorerie.statut_dossier_t not null default 'ouvert',
  ferme_le date,
  mode_attribution tresorerie.mode_attribution_t not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table tresorerie.dossier_recouvrement is 'Dossiers de recouvrement.';

create table tresorerie.action_recouvrement (
  id uuid primary key default gen_random_uuid(),
  dossier_id uuid not null references tresorerie.dossier_recouvrement (id) on delete cascade,
  type tresorerie.type_action_t not null,
  date_action timestamptz not null default now(),
  auteur_id uuid not null references public.users (id),
  note text,
  date_promesse date,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table tresorerie.action_recouvrement is 'Actions sur un dossier de recouvrement.';

create table tresorerie.relance (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users (id) on delete restrict,
  dossier_id uuid references tresorerie.dossier_recouvrement (id),
  type tresorerie.type_relance_t not null,
  date_envoi timestamptz not null default now(),
  montant_reclame numeric(12, 2) not null constraint relance_montant_reclame_check check (montant_reclame > 0),
  mois_de_retard integer not null constraint relance_mois_de_retard_check check (mois_de_retard >= 1),
  envoye_par uuid references public.users (id),
  email_destinataire text not null,
  statut_envoi tresorerie.statut_envoi_t not null default 'envoye',
  message_id text,
  canal text not null default 'mail' constraint relance_canal_check check (canal in ('mail', 'whatsapp')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table tresorerie.relance is 'Relances de cotisation (mail, WhatsApp).';

create table tresorerie.rapport_mensuel (
  id uuid primary key default gen_random_uuid(),
  mois date not null unique constraint rapport_mensuel_mois_check check (mois = date_trunc('month', mois)::date),
  exercice integer not null references tresorerie.exercice (annee),
  genere_le timestamptz not null default now(),
  envoye_le timestamptz,
  destinataires text[],
  pdf_path text not null,
  export_path text,
  sauvegarde_ok boolean not null default false,
  chiffres_cles jsonb not null,
  statut_envoi tresorerie.statut_envoi_t not null default 'envoye',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table tresorerie.rapport_mensuel is 'Rapport mensuel au Bureau.';

create table tresorerie.tiers (
  id uuid primary key default gen_random_uuid(),
  type tresorerie.type_tiers_t not null,
  nom text not null,
  email text,
  telephone text,
  siret text constraint tiers_siret_check check (siret ~ '^[0-9]{14}$'),
  stripe_customer_id text unique,
  notes text,
  est_actif boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  created_by uuid references public.users (id) on delete restrict
);
comment on table tresorerie.tiers is 'Tiers : donateurs, financeurs, partenaires, fournisseurs.';

create table tresorerie.financement (
  id uuid primary key default gen_random_uuid(),
  tiers_id uuid not null references tresorerie.tiers (id),
  type tresorerie.type_financement_t not null,
  objet text not null,
  event_id uuid references public.events (id),
  commission_id uuid references public.commissions (id) on delete set null,
  montant_demande numeric(12, 2) constraint financement_montant_demande_check check (montant_demande >= 0),
  montant_accorde numeric(12, 2) constraint financement_montant_accorde_check check (montant_accorde >= 0),
  statut tresorerie.statut_financement_t not null default 'demande',
  date_decision date,
  date_limite_justification date,
  document_path text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  created_by uuid references public.users (id) on delete restrict
);
comment on table tresorerie.financement is 'Financements : subventions, partenariats, mécénat.';

create table tresorerie.budget_ligne (
  id uuid primary key default gen_random_uuid(),
  exercice integer not null references tresorerie.exercice (annee),
  nature_id uuid not null references tresorerie.nature (id),
  commission_id uuid references public.commissions (id) on delete set null,
  event_id uuid references public.events (id),
  type tresorerie.type_budget_t not null,
  libelle text not null,
  mois date constraint budget_ligne_mois_check check (mois = date_trunc('month', mois)::date),
  montant numeric(12, 2) not null constraint budget_ligne_montant_check check (montant >= 0),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  created_by uuid references public.users (id) on delete restrict
);
comment on table tresorerie.budget_ligne is 'Budget prévisionnel par nature, commission, événement.';

create table tresorerie.demande_budget (
  id uuid primary key default gen_random_uuid(),
  exercice integer not null references tresorerie.exercice (annee),
  demandeur_id uuid not null references public.users (id),
  commission_id uuid not null references public.commissions (id),
  event_id uuid references public.events (id),
  description text not null,
  quantite integer not null default 1 constraint demande_budget_quantite_check check (quantite > 0),
  montant_unitaire numeric(12, 2) not null constraint demande_budget_montant_unitaire_check check (montant_unitaire >= 0),
  montant_total numeric(12, 2) not null generated always as (quantite * montant_unitaire) stored,
  statut tresorerie.statut_demande_t not null default 'soumise',
  montant_accorde numeric(12, 2) constraint demande_budget_montant_accorde_check check (montant_accorde >= 0),
  decide_par uuid references public.users (id),
  decide_le timestamptz,
  commentaire_decision text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table tresorerie.demande_budget is 'Demandes de budget des commissions.';

create table tresorerie.abonnement (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users (id) on delete restrict,
  stripe_subscription_id text not null unique,
  stripe_customer_id text not null,
  statut text not null,
  debut date not null,
  fin date,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table tresorerie.abonnement is 'Abonnements Stripe (prélèvement mensuel).';
comment on column tresorerie.abonnement.statut is 'Copie du statut Stripe.';

create table tresorerie.frais_bancaire (
  id uuid primary key default gen_random_uuid(),
  compte_id uuid not null references tresorerie.compte_tresorerie (id),
  exercice integer not null references tresorerie.exercice (annee),
  date_operation date not null,
  mois_rattachement date not null
    constraint frais_bancaire_mois_rattachement_check check (mois_rattachement = date_trunc('month', mois_rattachement)::date),
  montant numeric(12, 2) not null constraint frais_bancaire_montant_check check (montant > 0),
  libelle text not null,
  est_annule boolean not null default false,
  motif_annulation text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  created_by uuid references public.users (id) on delete restrict,
  constraint frais_bancaire_annulation_check check (not est_annule or nullif(btrim(motif_annulation), '') is not null)
);
comment on table tresorerie.frais_bancaire is 'Frais bancaires, suivis à part des dépenses.';

create table tresorerie.facture_recue (
  id uuid primary key default gen_random_uuid(),
  resend_message_id text not null unique,
  recu_le timestamptz not null,
  expediteur text not null,
  objet text,
  corps_texte text,
  pieces_jointes jsonb,
  montant_detecte numeric(12, 2),
  statut text not null default 'a_traiter'
    constraint facture_recue_statut_check check (statut in ('a_traiter', 'rattachee', 'ignoree')),
  traitee_par uuid references public.users (id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table tresorerie.facture_recue is 'Factures reçues par mail sur tresorerie@.';

-- 5.3 RLS activée sur chaque table, sans règle (tout accès direct refusé).
-- Les règles par droit viendront avec EB-007.
do $$
declare
  t record;
begin
  for t in
    select n.nspname, c.relname
    from pg_class c
    join pg_namespace n on n.oid = c.relnamespace
    where n.nspname in ('bureau', 'tresorerie') and c.relkind = 'r'
  loop
    execute format('alter table %I.%I enable row level security', t.nspname, t.relname);
  end loop;
end
$$;

-- -----------------------------------------------------------------------------
-- 6. Clés étrangères croisées (vers des tables créées plus bas dans le fichier)
-- -----------------------------------------------------------------------------
alter table tresorerie.paiement
  add constraint paiement_compte_id_fkey foreign key (compte_id) references tresorerie.compte_tresorerie (id),
  add constraint paiement_tiers_id_fkey foreign key (tiers_id) references tresorerie.tiers (id),
  add constraint paiement_financement_id_fkey foreign key (financement_id) references tresorerie.financement (id),
  add constraint paiement_abonnement_id_fkey foreign key (abonnement_id) references tresorerie.abonnement (id);

alter table tresorerie.mouvement
  add constraint mouvement_nature_id_fkey foreign key (nature_id) references tresorerie.nature (id),
  add constraint mouvement_tiers_id_fkey foreign key (tiers_id) references tresorerie.tiers (id),
  add constraint mouvement_depense_recurrente_id_fkey foreign key (depense_recurrente_id) references tresorerie.depense_recurrente (id),
  add constraint mouvement_facture_recue_id_fkey foreign key (facture_recue_id) references tresorerie.facture_recue (id);

alter table tresorerie.depense_recurrente
  add constraint depense_recurrente_tiers_id_fkey foreign key (tiers_id) references tresorerie.tiers (id);

-- Index des clés étrangères (jointures et contrôles ON DELETE).
create index on bureau.google_accounts (created_by);
create index on bureau.roles (created_by);
create index on bureau.role_assignments (role_id);
create index on bureau.role_assignments (user_id);
create index on bureau.role_assignments (assigned_by);
create index on bureau.one_off_rights (user_id);
create index on bureau.one_off_rights (granted_by);
create index on bureau.settings (updated_by);
create index on bureau.google_sync_log (subject_user_id);
create index on bureau.engagement_alerts (user_id);
create index on bureau.engagement_followups (alert_id);
create index on bureau.engagement_followups (author_id);
create index on bureau.member_assessments (user_id);
create index on bureau.member_assessments (author_id);
create index on bureau.tasks (commission_id);
create index on bureau.tasks (owner_id);
create index on bureau.tasks (validated_by);
create index on bureau.tasks (created_by);
create index on bureau.commission_objectives (commission_id);
create index on bureau.commission_objectives (created_by);
create index on bureau.audit_log (schema_name, table_name, row_id);
create index on bureau.audit_log (target_user_id);
create index on bureau.audit_log (actor_user_id);
create index on bureau.audit_log (at);

create index on tresorerie.exercice (cloture_par);
create index on tresorerie.grille_tarifaire (created_by);
create index on tresorerie.statut_cotisant (created_by);
create index on tresorerie.echeance (exercice);
create index on tresorerie.echeance (tarif_id);
create index on tresorerie.echeance (annulee_par);
create index on tresorerie.echeance (created_by);
create index on tresorerie.paiement (compte_id);
create index on tresorerie.paiement (user_id);
create index on tresorerie.paiement (tiers_id);
create index on tresorerie.paiement (event_id);
create index on tresorerie.paiement (financement_id);
create index on tresorerie.paiement (rattache_par);
create index on tresorerie.paiement (abonnement_id);
create index on tresorerie.paiement (created_by);
create index on tresorerie.compte_tresorerie (detenteur_id);
create index on tresorerie.mouvement (exercice);
create index on tresorerie.mouvement (compte_id);
create index on tresorerie.mouvement (transfert_id);
create index on tresorerie.mouvement (mois_rattachement);
create index on tresorerie.mouvement (nature_id);
create index on tresorerie.mouvement (commission_id);
create index on tresorerie.mouvement (paiement_id);
create index on tresorerie.mouvement (event_id);
create index on tresorerie.mouvement (tiers_id);
create index on tresorerie.mouvement (depense_recurrente_id);
create index on tresorerie.mouvement (paye_par_user_id);
create index on tresorerie.mouvement (saisi_par);
create index on tresorerie.mouvement (seance_id);
create index on tresorerie.mouvement (facture_recue_id);
create index on tresorerie.nature (parent_id);
create index on tresorerie.avance_membre (user_id);
create index on tresorerie.avance_membre (remboursement_mouvement_id);
create index on tresorerie.avance_membre (created_by);
create index on tresorerie.depense_recurrente (nature_id);
create index on tresorerie.depense_recurrente (commission_id);
create index on tresorerie.depense_recurrente (tiers_id);
create index on tresorerie.depense_recurrente (compte_id);
create index on tresorerie.depense_recurrente (created_by);
create index on tresorerie.dossier_recouvrement (user_id);
create index on tresorerie.dossier_recouvrement (responsable_id);
create index on tresorerie.action_recouvrement (dossier_id);
create index on tresorerie.action_recouvrement (auteur_id);
create index on tresorerie.relance (user_id);
create index on tresorerie.relance (dossier_id);
create index on tresorerie.relance (envoye_par);
create index on tresorerie.rapport_mensuel (exercice);
create index on tresorerie.tiers (created_by);
create index on tresorerie.financement (tiers_id);
create index on tresorerie.financement (event_id);
create index on tresorerie.financement (commission_id);
create index on tresorerie.financement (created_by);
create index on tresorerie.budget_ligne (exercice);
create index on tresorerie.budget_ligne (nature_id);
create index on tresorerie.budget_ligne (commission_id);
create index on tresorerie.budget_ligne (event_id);
create index on tresorerie.budget_ligne (created_by);
create index on tresorerie.demande_budget (exercice);
create index on tresorerie.demande_budget (demandeur_id);
create index on tresorerie.demande_budget (commission_id);
create index on tresorerie.demande_budget (event_id);
create index on tresorerie.demande_budget (decide_par);
create index on tresorerie.abonnement (user_id);
create index on tresorerie.frais_bancaire (compte_id);
create index on tresorerie.frais_bancaire (exercice);
create index on tresorerie.frais_bancaire (created_by);
create index on tresorerie.facture_recue (traitee_par);

-- -----------------------------------------------------------------------------
-- 7. Fonctions et triggers
-- -----------------------------------------------------------------------------

-- 7.1 Date du jour à Paris (AGENTS.md, règle 4)
create function bureau.today_paris()
returns date
language sql
stable
set search_path = ''
as $$
  select (now() at time zone 'Europe/Paris')::date
$$;
comment on function bureau.today_paris() is 'Date du jour en Europe/Paris.';

-- 7.2 updated_at
create function bureau.set_updated_at()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  new.updated_at := now();
  return new;
end
$$;

do $$
declare
  t record;
begin
  for t in
    select c.table_schema, c.table_name
    from information_schema.columns c
    join information_schema.tables tb
      on tb.table_schema = c.table_schema and tb.table_name = c.table_name
    where c.table_schema in ('bureau', 'tresorerie')
      and c.column_name = 'updated_at'
      and tb.table_type = 'BASE TABLE'
  loop
    execute format(
      'create trigger set_updated_at before update on %I.%I for each row execute function bureau.set_updated_at()',
      t.table_schema, t.table_name
    );
  end loop;
end
$$;

-- 7.3 Audit générique
-- L'API pose, pour la transaction, avec set_config(nom, valeur, true) :
--   app.actor_user_id : public.users.id de l'auteur (vide = système)
--   app.name          : 'em', 'eb' ou 'system'
--   app.reason        : motif (obligatoire pour modifier une table tresorerie)
-- Arguments du trigger : colonnes de la clé de la ligne (par défaut « id »).
-- password_hash n'est jamais recopié dans le journal.
create function bureau.audit_row()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_before jsonb;
  v_after jsonb;
  v_row jsonb;
  v_keys text[];
  v_row_id text;
  v_target text;
begin
  if tg_op in ('UPDATE', 'DELETE') then
    v_before := to_jsonb(old) - 'password_hash';
  end if;
  if tg_op in ('INSERT', 'UPDATE') then
    v_after := to_jsonb(new) - 'password_hash';
  end if;

  -- Une mise à jour qui ne change rien (hors updated_at) n'est pas journalisée.
  if tg_op = 'UPDATE' and (v_before - 'updated_at') = (v_after - 'updated_at') then
    return null;
  end if;

  v_row := coalesce(v_after, v_before);
  v_keys := case when tg_nargs = 0 then array['id'] else tg_argv end;
  select string_agg(v_row ->> k, ':' order by ord) into v_row_id
  from unnest(v_keys) with ordinality as u (k, ord);

  if tg_table_schema = 'public' and tg_table_name = 'users' then
    v_target := v_row ->> 'id';
  else
    v_target := coalesce(v_row ->> 'user_id', v_row ->> 'guest_user_id');
  end if;

  insert into bureau.audit_log (
    actor_user_id, app, action, schema_name, table_name, row_id, target_user_id, before, after, reason
  ) values (
    nullif(current_setting('app.actor_user_id', true), '')::uuid,
    nullif(current_setting('app.name', true), ''),
    lower(tg_op),
    tg_table_schema,
    tg_table_name,
    v_row_id,
    v_target::uuid,
    v_before,
    v_after,
    nullif(btrim(current_setting('app.reason', true)), '')
  );
  return null;
end
$$;
comment on function bureau.audit_row() is 'Trigger d''audit générique : écrit une ligne dans bureau.audit_log.';

-- Le journal est en ajout seul.
create function bureau.refuse_audit_change()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  raise exception 'audit_log_immuable'
    using detail = 'Le journal d''audit ne se modifie pas et ne se supprime pas.';
end
$$;

create trigger refuse_change before update or delete on bureau.audit_log
  for each row execute function bureau.refuse_audit_change();
create trigger refuse_truncate before truncate on bureau.audit_log
  for each statement execute function bureau.refuse_audit_change();

-- Pose du trigger d'audit sur toutes les tables bureau et tresorerie
-- (sauf audit_log), avec la clé de chaque table.
do $$
declare
  t record;
  v_args text;
begin
  for t in
    select n.nspname, c.relname
    from pg_class c
    join pg_namespace n on n.oid = c.relnamespace
    where n.nspname in ('bureau', 'tresorerie') and c.relkind = 'r' and c.relname <> 'audit_log'
  loop
    v_args := case t.nspname || '.' || t.relname
      when 'bureau.role_rights' then '''role_id'', ''module'', ''part'''
      when 'bureau.settings' then '''module'', ''key'''
      when 'tresorerie.exercice' then '''annee'''
      else ''
    end;
    execute format(
      'create trigger audit_row after insert or update or delete on %I.%I for each row execute function bureau.audit_row(%s)',
      t.nspname, t.relname, v_args
    );
  end loop;
end
$$;

-- Tables sensibles de public : seul ajout fait sur public (un trigger, aucune
-- colonne, aucune contrainte).
create trigger audit_row after insert or update or delete on public.users
  for each row execute function bureau.audit_row();
create trigger audit_row after insert or update or delete on public.commission_members
  for each row execute function bureau.audit_row();
create trigger audit_row after insert or update or delete on public.session_attendances
  for each row execute function bureau.audit_row();
create trigger audit_row after insert or update or delete on public.guest_decisions
  for each row execute function bureau.audit_row();

-- -----------------------------------------------------------------------------
-- 8. Garde-fous financiers (RG-01, RG-13)
-- -----------------------------------------------------------------------------

-- 8.1 Aucune suppression sur les tables tresorerie : on annule avec un motif.
create function tresorerie.refuse_delete()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  raise exception 'suppression_interdite'
    using detail = format('Aucune suppression sur %I.%I : annuler avec un motif.', tg_table_schema, tg_table_name);
end
$$;

-- 8.2 Toute modification d'une ligne tresorerie exige un motif (app.reason).
create function tresorerie.require_reason()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if nullif(btrim(current_setting('app.reason', true)), '') is null then
    raise exception 'motif_obligatoire'
      using detail = format('Modifier %I.%I exige un motif (app.reason).', tg_table_schema, tg_table_name);
  end if;
  return new;
end
$$;

-- 8.3 Aucune écriture sur un exercice clôturé (mouvement, frais_bancaire).
create function tresorerie.check_exercice_ouvert()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if exists (
    select 1 from tresorerie.exercice e
    where e.est_cloture
      and (e.annee = new.exercice or (tg_op = 'UPDATE' and e.annee = old.exercice))
  ) then
    raise exception 'exercice_cloture'
      using detail = format('L''exercice %s est clôturé : aucune écriture possible.', new.exercice);
  end if;
  return new;
end
$$;

do $$
declare
  t record;
begin
  for t in
    select c.relname
    from pg_class c
    join pg_namespace n on n.oid = c.relnamespace
    where n.nspname = 'tresorerie' and c.relkind = 'r'
  loop
    execute format(
      'create trigger refuse_delete before delete on tresorerie.%I for each row execute function tresorerie.refuse_delete()',
      t.relname
    );
    execute format(
      'create trigger refuse_truncate before truncate on tresorerie.%I for each statement execute function tresorerie.refuse_delete()',
      t.relname
    );
    execute format(
      'create trigger require_reason before update on tresorerie.%I for each row execute function tresorerie.require_reason()',
      t.relname
    );
  end loop;
end
$$;

create trigger check_exercice_ouvert before insert or update on tresorerie.mouvement
  for each row execute function tresorerie.check_exercice_ouvert();
create trigger check_exercice_ouvert before insert or update on tresorerie.frais_bancaire
  for each row execute function tresorerie.check_exercice_ouvert();

-- -----------------------------------------------------------------------------
-- 9. Vues (security_invoker : la vue s'exécute avec les droits du lecteur)
-- -----------------------------------------------------------------------------

-- 9.1 bureau.v_public_bureau : page Bureau de l'EM. Nom, photo et fonction
-- seulement, jamais les droits. Lue par l'EM, qui filtre lui-même.
create view bureau.v_public_bureau
with (security_invoker = true)
as
select
  u.id as user_id,
  u.first_name,
  u.last_name,
  u.avatar_url,
  r.public_title
from bureau.role_assignments ra
join bureau.roles r on r.id = ra.role_id
join public.users u on u.id = ra.user_id
where r.public_title is not null
  and u.status = 'active'
  and ra.starts_on <= bureau.today_paris()
  and (ra.ends_on is null or ra.ends_on >= bureau.today_paris());
comment on view bureau.v_public_bureau is 'Page Bureau de l''EM : nom, photo et fonction des rôles en cours.';

-- 9.2 bureau.v_effective_rights : rôles en cours et droits ponctuels non
-- expirés ; pour une même partie de module, le niveau le plus élevé l'emporte.
create view bureau.v_effective_rights
with (security_invoker = true)
as
with sources as (
  select ra.user_id, rr.module, rr.part, rr.level
  from bureau.role_assignments ra
  join bureau.role_rights rr on rr.role_id = ra.role_id
  where ra.starts_on <= bureau.today_paris()
    and (ra.ends_on is null or ra.ends_on >= bureau.today_paris())
  union all
  select o.user_id, o.module, o.part, o.level
  from bureau.one_off_rights o
  where o.starts_at <= now() and o.expires_at > now()
)
select
  user_id,
  module,
  part,
  (array['none', 'read', 'write'])[
    max(case level when 'write' then 3 when 'read' then 2 else 1 end)
  ] as level
from sources
group by user_id, module, part;
comment on view bureau.v_effective_rights is 'Droits effectifs par personne, module et partie (le plus élevé l''emporte).';

-- 9.3 tresorerie.v_mois_dus : répartition calculée des paiements de
-- cotisation sur les échéances, du plus ancien mois au plus récent (RG-04).
-- Ne garde que les mois restant dus. En retard à partir du 5 du mois (RG-14).
create view tresorerie.v_mois_dus
with (security_invoker = true)
as
with paye as (
  select p.user_id, sum(p.montant_brut) as total_paye
  from tresorerie.paiement p
  where p.type_recette = 'cotisation' and p.statut = 'rattache' and p.user_id is not null
  group by p.user_id
),
cumul as (
  select
    e.id as echeance_id,
    e.user_id,
    e.exercice,
    e.mois,
    e.statut_cotisant,
    e.montant_du,
    sum(e.montant_du) over (partition by e.user_id order by e.mois) as cumul_du,
    coalesce(pa.total_paye, 0) as total_paye
  from tresorerie.echeance e
  left join paye pa on pa.user_id = e.user_id
  where not e.est_annulee
),
reparti as (
  select
    c.*,
    greatest(0, least(c.montant_du, c.total_paye - (c.cumul_du - c.montant_du))) as montant_paye
  from cumul c
)
select
  r.user_id,
  r.echeance_id,
  r.exercice,
  r.mois,
  r.statut_cotisant,
  r.montant_du,
  r.montant_paye,
  r.montant_du - r.montant_paye as reste_du,
  bureau.today_paris() >= r.mois + 4 as est_en_retard
from reparti r
where r.montant_du - r.montant_paye > 0;
comment on view tresorerie.v_mois_dus is 'Mois restant dus par membre, du plus ancien au plus récent (RG-04, RG-14). Filtré par l''API EM.';

-- 9.4 tresorerie.v_situation_membre : dû, payé, solde, état. Solde négatif =
-- en avance (RG-04).
create view tresorerie.v_situation_membre
with (security_invoker = true)
as
with membres as (
  select user_id from tresorerie.statut_cotisant
  union
  select user_id from tresorerie.echeance
  union
  select user_id from tresorerie.paiement where type_recette = 'cotisation' and user_id is not null
),
du as (
  select user_id, sum(montant_du) as total_du
  from tresorerie.echeance
  where not est_annulee
  group by user_id
),
paye as (
  select user_id, sum(montant_brut) as total_paye
  from tresorerie.paiement
  where type_recette = 'cotisation' and statut = 'rattache' and user_id is not null
  group by user_id
),
retard as (
  select user_id, count(*) as nb_mois_en_retard, sum(reste_du) as montant_en_retard
  from tresorerie.v_mois_dus
  where est_en_retard
  group by user_id
)
select
  m.user_id,
  coalesce(d.total_du, 0) as total_du,
  coalesce(p.total_paye, 0) as total_paye,
  coalesce(d.total_du, 0) - coalesce(p.total_paye, 0) as solde,
  coalesce(r.nb_mois_en_retard, 0) as nb_mois_en_retard,
  coalesce(r.montant_en_retard, 0) as montant_en_retard,
  case
    when coalesce(r.nb_mois_en_retard, 0) > 0 then 'en_retard'
    when coalesce(d.total_du, 0) - coalesce(p.total_paye, 0) < 0 then 'en_avance'
    else 'a_jour'
  end as etat
from membres m
left join du d on d.user_id = m.user_id
left join paye p on p.user_id = m.user_id
left join retard r on r.user_id = m.user_id;
comment on view tresorerie.v_situation_membre is 'Situation de cotisation par membre : dû, payé, solde, état. Filtré par l''API EM.';

-- 9.5 tresorerie.v_historique_cotisations : paiements de cotisation du membre,
-- avec les mois couverts calculés (même répartition que v_mois_dus, paiements
-- pris par date d'encaissement). ref_externe sert de référence au reçu.
create view tresorerie.v_historique_cotisations
with (security_invoker = true)
as
with pay as (
  select
    p.id, p.user_id,
    sum(p.montant_brut) over (partition by p.user_id order by p.date_paiement, p.id) as fin_cumul,
    p.montant_brut
  from tresorerie.paiement p
  where p.type_recette = 'cotisation' and p.statut = 'rattache' and p.user_id is not null
),
ech as (
  select
    e.user_id, e.mois,
    sum(e.montant_du) over (partition by e.user_id order by e.mois) as fin_cumul,
    e.montant_du
  from tresorerie.echeance e
  where not e.est_annulee and e.montant_du > 0
),
couverture as (
  select
    pay.id as paiement_id,
    jsonb_agg(
      jsonb_build_object(
        'mois', ech.mois,
        'montant', least(pay.fin_cumul, ech.fin_cumul) - greatest(pay.fin_cumul - pay.montant_brut, ech.fin_cumul - ech.montant_du)
      )
      order by ech.mois
    ) as mois_couverts
  from pay
  join ech
    on ech.user_id = pay.user_id
   and ech.fin_cumul - ech.montant_du < pay.fin_cumul
   and pay.fin_cumul - pay.montant_brut < ech.fin_cumul
  group by pay.id
)
select
  p.user_id,
  p.id as paiement_id,
  p.date_paiement,
  p.source,
  p.statut,
  p.montant_brut,
  p.frais,
  p.montant_net,
  p.ref_externe,
  coalesce(c.mois_couverts, '[]'::jsonb) as mois_couverts
from tresorerie.paiement p
left join couverture c on c.paiement_id = p.id
where p.type_recette = 'cotisation' and p.user_id is not null;
comment on view tresorerie.v_historique_cotisations is 'Paiements de cotisation par membre, avec mois couverts calculés. Filtré par l''API EM.';

-- 9.6 tresorerie.v_solde_compte : solde par porte-monnaie (mouvements payés non
-- annulés et frais bancaires non annulés).
create view tresorerie.v_solde_compte
with (security_invoker = true)
as
select
  c.id as compte_id,
  c.libelle,
  c.type,
  c.est_actif,
  c.solde_ouverture
    + coalesce((
        select sum(case m.sens when 'entree' then m.montant else -m.montant end)
        from tresorerie.mouvement m
        where m.compte_id = c.id and m.statut = 'payee' and not m.est_annule
      ), 0)
    - coalesce((
        select sum(f.montant)
        from tresorerie.frais_bancaire f
        where f.compte_id = c.id and not f.est_annule
      ), 0) as solde
from tresorerie.compte_tresorerie c;
comment on view tresorerie.v_solde_compte is 'Solde par porte-monnaie.';

-- 9.7 tresorerie.v_solde_apres_reglements : solde total moins les dépenses à
-- régler (RG-15).
create view tresorerie.v_solde_apres_reglements
with (security_invoker = true)
as
with solde as (
  select coalesce(sum(solde), 0) as solde_disponible from tresorerie.v_solde_compte
),
a_regler as (
  select coalesce(sum(montant), 0) as depenses_a_regler
  from tresorerie.mouvement
  where type = 'depense' and statut = 'prevue' and not est_annule
)
select
  s.solde_disponible,
  a.depenses_a_regler,
  s.solde_disponible - a.depenses_a_regler as solde_apres_reglements
from solde s cross join a_regler a;
comment on view tresorerie.v_solde_apres_reglements is 'Solde disponible moins les dépenses à régler (RG-15).';

-- 9.8 tresorerie.v_avances_en_cours : avances de membres à rembourser (RG-10).
create view tresorerie.v_avances_en_cours
with (security_invoker = true)
as
select
  a.id as avance_id,
  a.user_id,
  a.montant,
  a.mouvement_id,
  m.date_operation,
  m.libelle,
  bureau.today_paris() - m.date_operation as jours_depuis
from tresorerie.avance_membre a
join tresorerie.mouvement m on m.id = a.mouvement_id
where a.statut = 'a_rembourser' and not m.est_annule;
comment on view tresorerie.v_avances_en_cours is 'Avances de membres à rembourser (RG-10).';

-- 9.9 tresorerie.v_blocage_seances : loyer de salle d'un mois précédent
-- impayé ; une ligne bloque la création d'une séance (RG-16).
create view tresorerie.v_blocage_seances
with (security_invoker = true)
as
select
  m.id as mouvement_id,
  m.seance_id,
  m.mois_rattachement,
  m.montant,
  m.date_limite
from tresorerie.mouvement m
join tresorerie.nature n on n.id = m.nature_id
where m.type = 'depense'
  and m.seance_id is not null
  and n.code = 'location'
  and m.statut = 'prevue'
  and not m.est_annule
  and m.mois_rattachement < date_trunc('month', bureau.today_paris())::date;
comment on view tresorerie.v_blocage_seances is 'Loyers de salle impayés d''un mois précédent : bloquent la création d''une séance (RG-16).';

-- 9.10 tresorerie.v_depenses_par_commission : total des dépenses non annulées
-- par commission et par mois (Bureau compris).
create view tresorerie.v_depenses_par_commission
with (security_invoker = true)
as
select
  m.exercice,
  m.mois_rattachement as mois,
  m.commission_id,
  c.name as commission_name,
  sum(m.montant) as total,
  coalesce(sum(m.montant) filter (where m.statut = 'payee'), 0) as total_payee,
  coalesce(sum(m.montant) filter (where m.statut = 'prevue'), 0) as total_a_regler
from tresorerie.mouvement m
join public.commissions c on c.id = m.commission_id
where m.type = 'depense' and not m.est_annule
group by m.exercice, m.mois_rattachement, m.commission_id, c.name;
comment on view tresorerie.v_depenses_par_commission is 'Total des dépenses par commission et par mois (Bureau compris).';

-- 9.11 tresorerie.v_comparaison_n_1 : recettes et dépenses payées d'un mois,
-- comparées au même mois de l'année précédente. Transferts exclus.
create view tresorerie.v_comparaison_n_1
with (security_invoker = true)
as
with par_mois as (
  select
    m.mois_rattachement as mois,
    coalesce(sum(m.montant) filter (where m.type = 'recette'), 0) as recettes,
    coalesce(sum(m.montant) filter (where m.type = 'depense'), 0) as depenses
  from tresorerie.mouvement m
  where m.type <> 'transfert' and m.statut = 'payee' and not m.est_annule
  group by m.mois_rattachement
)
select
  cur.mois,
  cur.recettes,
  cur.depenses,
  (cur.mois - interval '1 year')::date as mois_n_1,
  coalesce(prev.recettes, 0) as recettes_n_1,
  coalesce(prev.depenses, 0) as depenses_n_1
from par_mois cur
left join par_mois prev on prev.mois = (cur.mois - interval '1 year')::date;
comment on view tresorerie.v_comparaison_n_1 is 'Recettes et dépenses d''un mois comparées au même mois de N-1.';

-- 9.12 bureau.v_engagement_indicators : compteurs bruts par axe, sans seuil
-- (les seuils viendront de bureau.settings). Un membre par ligne.
create view bureau.v_engagement_indicators
with (security_invoker = true)
as
select
  u.id as user_id,
  -- présence
  (select count(*) from public.session_attendances sa where sa.user_id = u.id) as presence_seances,
  (select max(sa.recorded_at) from public.session_attendances sa where sa.user_id = u.id) as presence_derniere,
  -- cotisation
  coalesce(sm.nb_mois_en_retard, 0) as cotisation_mois_en_retard,
  coalesce(sm.solde, 0) as cotisation_solde,
  -- commissions
  (select count(*) from public.commission_members cm where cm.user_id = u.id and cm.left_at is null) as commissions_actives,
  -- vie asso
  (select count(*) from public.event_registrations er where er.user_id = u.id and er.cancelled_at is null) as vie_asso_evenements
from public.users u
left join tresorerie.v_situation_membre sm on sm.user_id = u.id
where u.role = 'member';
comment on view bureau.v_engagement_indicators is 'Compteurs bruts d''engagement par axe (présence, cotisation, commissions, vie asso), sans seuil.';

-- -----------------------------------------------------------------------------
-- 10. Contrôle final des droits : rien de bureau ni de tresorerie n'est
-- accessible à public, anon ou authenticated. L'EM lit les 4 vues avec le
-- rôle postgres et filtre lui-même sur le membre connecté.
-- -----------------------------------------------------------------------------
revoke all on all tables in schema bureau, tresorerie from public;
revoke all on all sequences in schema bureau, tresorerie from public;
revoke all on all functions in schema bureau, tresorerie from public;

do $$
declare
  r text;
begin
  foreach r in array array['anon', 'authenticated'] loop
    if exists (select 1 from pg_roles where rolname = r) then
      execute format('revoke all on all tables in schema bureau, tresorerie from %I', r);
      execute format('revoke all on all sequences in schema bureau, tresorerie from %I', r);
      execute format('revoke all on all functions in schema bureau, tresorerie from %I', r);
    end if;
  end loop;
end
$$;

commit;
