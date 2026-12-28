-- =============================================================================
-- EB-002 : rôle de connexion de l'API Espace Bureau (eb_api)
-- =============================================================================
-- Décision : docs/decisions/0012-role-eb-api.md.
-- Prérequis : migration EM (schéma public v2) et 202612231200_schemas_bureau_tresorerie.sql.
--
-- L'API EB se connecte avec eb_api, jamais avec postgres. Ses droits sont ceux du tableau
-- docs/schema-workspace/qui_ecrit_quoi.csv :
--   - SELECT, INSERT, UPDATE sur ce que l'EB écrit ;
--   - SELECT sur ce que l'EB lit seulement (dont bureau.audit_log, écrit par trigger) ;
--   - aucun droit sur ce que seule l'EM utilise (otps, books, book_*, calendar_feeds,
--     alembic_version) ;
--   - aucun DELETE : l'historique remplace la suppression. Un besoin futur passe par une
--     migration.
--
-- bypassrls : la RLS est activée sans règle sur bureau, tresorerie et public. Elle reste la
-- barrière contre anon et authenticated (API de données Supabase) ; eb_api la traverse et ses
-- droits sont limités table par table. Aucune règle RLS n'est posée sur public.
--
-- Mot de passe : jamais dans ce fichier. Il est posé à la main, une fois la migration
-- appliquée (README, section « Environnements »).
-- Sur public, cette migration ne pose que des droits (grants), aucune table, colonne ni
-- contrainte.
-- =============================================================================

begin;

-- -----------------------------------------------------------------------------
-- 1. Rôle
-- -----------------------------------------------------------------------------
create role eb_api with login bypassrls noinherit nocreatedb nocreaterole noreplication
  connection limit 20;
comment on role eb_api is 'Connexion de l''API Espace Bureau (EB-002). Droits : qui_ecrit_quoi.csv. Jamais postgres.';

-- Délais par défaut : une requête bloquée ne garde pas une connexion du pooler.
alter role eb_api set statement_timeout = '15s';
alter role eb_api set idle_in_transaction_session_timeout = '30s';

-- -----------------------------------------------------------------------------
-- 2. Schémas et fonctions
-- -----------------------------------------------------------------------------
grant usage on schema bureau, tresorerie, public to eb_api;

-- Lue par les vues (security_invoker) et par l'API.
grant execute on function bureau.today_paris() to eb_api;

-- -----------------------------------------------------------------------------
-- 3. Tables et vues (liste tirée de qui_ecrit_quoi.csv, objet par objet)
-- -----------------------------------------------------------------------------
-- bureau : tables écrites par l'EB (12)
grant select, insert, update on
  bureau.google_accounts,
  bureau.roles,
  bureau.role_rights,
  bureau.role_assignments,
  bureau.one_off_rights,
  bureau.settings,
  bureau.google_sync_log,
  bureau.engagement_alerts,
  bureau.engagement_followups,
  bureau.member_assessments,
  bureau.tasks,
  bureau.commission_objectives
to eb_api;

-- bureau : tables lues seulement par l'EB (1)
grant select on
  bureau.audit_log
to eb_api;

-- bureau : vues lues par l'EB (3)
grant select on
  bureau.v_public_bureau,
  bureau.v_effective_rights,
  bureau.v_engagement_indicators
to eb_api;

-- tresorerie : tables écrites par l'EB (21)
grant select, insert, update on
  tresorerie.exercice,
  tresorerie.grille_tarifaire,
  tresorerie.statut_cotisant,
  tresorerie.echeance,
  tresorerie.paiement,
  tresorerie.compte_tresorerie,
  tresorerie.mouvement,
  tresorerie.nature,
  tresorerie.avance_membre,
  tresorerie.depense_recurrente,
  tresorerie.dossier_recouvrement,
  tresorerie.action_recouvrement,
  tresorerie.relance,
  tresorerie.rapport_mensuel,
  tresorerie.tiers,
  tresorerie.financement,
  tresorerie.budget_ligne,
  tresorerie.demande_budget,
  tresorerie.abonnement,
  tresorerie.frais_bancaire,
  tresorerie.facture_recue
to eb_api;

-- tresorerie : vues lues par l'EB (9)
grant select on
  tresorerie.v_situation_membre,
  tresorerie.v_mois_dus,
  tresorerie.v_historique_cotisations,
  tresorerie.v_solde_compte,
  tresorerie.v_solde_apres_reglements,
  tresorerie.v_avances_en_cours,
  tresorerie.v_blocage_seances,
  tresorerie.v_depenses_par_commission,
  tresorerie.v_comparaison_n_1
to eb_api;

-- public : tables écrites par l'EB (41)
grant select, insert, update on
  public.activity_templates,
  public.locations,
  public.session_objectives,
  public.work_groups,
  public.work_group_members,
  public.commission_applications,
  public.polls,
  public.poll_questions,
  public.poll_options,
  public.questionnaires,
  public.questionnaire_questions,
  public.questionnaire_options,
  public.themes,
  public.theme_proposal_windows,
  public.award_categories,
  public.award_candidates,
  public.award_settings,
  public.award_winners,
  public.user_award_wins,
  public.users,
  public.commissions,
  public.commission_members,
  public.sessions,
  public.session_registrations,
  public.session_invites,
  public.feedbacks,
  public.commission_permissions,
  public.attendance_windows,
  public.session_attendances,
  public.guest_decisions,
  public.guest_limit_exceptions,
  public.events,
  public.announcements,
  public.announcement_targets,
  public.notifications,
  public.push_subscriptions,
  public.email_daily_counters,
  public.projects,
  public.project_milestones,
  public.taskforces,
  public.governance_documents
to eb_api;

-- public : tables lues seulement par l'EB (14)
grant select on
  public.invitation_requests,
  public.poll_votes,
  public.questionnaire_responses,
  public.questionnaire_answers,
  public.award_nominations,
  public.award_votes,
  public.resources,
  public.member_consents,
  public.resource_reads,
  public.event_registrations,
  public.announcement_reads,
  public.notification_preferences,
  public.taskforce_members,
  public.taskforce_tasks
to eb_api;

-- public : vues lues par l'EB (4)
grant select on
  public.active_members,
  public.member_current_consents,
  public.directory_members,
  public.guest_invitation_counts
to eb_api;

-- -----------------------------------------------------------------------------
-- 4. Séquences des tables écrites par l'EB
-- -----------------------------------------------------------------------------
grant usage, select on sequence public.award_settings_id_seq to eb_api;

commit;
