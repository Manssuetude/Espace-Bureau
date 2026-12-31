# Migrations des schémas « bureau » et « tresorerie »

> Toute évolution de la base de l'Espace Bureau passe par un fichier de ce dossier. Le schéma `public` (Espace Membre, Alembic) n'est jamais modifié ici : on y pose seulement les triggers d'audit.

La référence du schéma est [`docs/schema-workspace/`](../docs/schema-workspace/README.md) (dictionnaire, qui écrit quoi, valeurs). En cas d'écart avec `docs/modules/tresorerie/`, c'est elle qui fait foi.

## Migrations

| Fichier                                                                                                     | Contenu                                                                                                                                                                                                                                                                                                                                            |
| ----------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [`202612231200_schemas_bureau_tresorerie.sql`](migrations/202612231200_schemas_bureau_tresorerie.sql)       | Schémas `bureau` et `tresorerie` au complet (EB-004, EB-007, EB-012)                                                                                                                                                                                                                                                                               |
| [`202612281200_role_eb_api.sql`](migrations/202612281200_role_eb_api.sql)                                   | Rôle `eb_api` de l'API EB et ses droits (EB-002, [décision 0012](../docs/decisions/0012-role-eb-api.md))                                                                                                                                                                                                                                           |
| [`202612282000_eb_api_retrait_plan_seance.sql`](migrations/202612282000_eb_api_retrait_plan_seance.sql)     | `eb_api` ne fait plus que lire `activity_templates`, `session_objectives`, `work_groups` et `work_group_members` : plan de séance et groupes de travail passent à l'EM (décision du 28/12, préalable d'EB-007)                                                                                                                                     |
| [`202612282100_droits_bureau.sql`](migrations/202612282100_droits_bureau.sql)                               | Liste des parties, portée commission, fin et révocation avec raison, accès à l'EB, rôles par défaut (EB-007, [décision 0014](../docs/decisions/0014-modele-de-droits.md)) ; test : `tests/202612282100_droits_bureau_test.sql`                                                                                                                     |
| [`202612282200_connexion_code.sql`](migrations/202612282200_connexion_code.sql)                             | Codes de connexion et sessions (`bureau.login_codes`, `bureau.login_sessions`), sans audit ni suppression (EB-006, [décision 0015](../docs/decisions/0015-connexion-par-code.md)) ; test : `tests/202612282200_connexion_code_test.sql`                                                                                                            |
| [`202612291000_taches_planifiees.sql`](migrations/202612291000_taches_planifiees.sql)                       | Suivi des tâches planifiées (`bureau.scheduled_runs`, `bureau.scheduled_task_runs`), verrou d'une exécution par jour pour le cron (COM-015, [décision 0016](../docs/decisions/0016-taches-planifiees.md)) ; test : `tests/202612291000_taches_planifiees_test.sql`                                                                                 |
| [`202612291400_horodatage_taches.sql`](migrations/202612291400_horodatage_taches.sql)                       | Début et fin réels des tâches planifiées (`clock_timestamp()`, `now()` étant figé pendant une transaction) (COM-015) ; test : `tests/202612291400_horodatage_taches_test.sql`                                                                                                                                                                      |
| [`202612291800_vues_em_api.sql`](migrations/202612291800_vues_em_api.sql)                                   | `em_api` (API EM) lit 4 vues, passées en `security_invoker = false`, et rien d'autre (EB-108, [décision 0017](../docs/decisions/0017-vues-em-api.md)) ; prérequis : rôle `em_api` (EM-065) ; test : `tests/202612291800_vues_em_api_test.sql`                                                                                                      |
| [`202612302200_parametres_em.sql`](migrations/202612302200_parametres_em.sql)                               | `em_api` lit les paramètres qui le concernent par `bureau.v_parametres_em` ; valeurs par défaut des deux messages (EB-015, [décision 0017](../docs/decisions/0017-vues-em-api.md)) ; test : `tests/202612302200_parametres_em_test.sql`                                                                                                            |
| [`202612302300_eb_api_retrait_appareils.sql`](migrations/202612302300_eb_api_retrait_appareils.sql)         | `eb_api` peut supprimer dans `public.push_subscriptions`, et seulement là (EB-016, [décision 0018](../docs/decisions/0018-notifications-appareils.md)) ; test : `tests/202612302300_eb_api_retrait_appareils_test.sql`                                                                                                                             |
| [`202612302330_suspensions_membres.sql`](migrations/202612302330_suspensions_membres.sql)                   | Suspensions des membres avec date, raison et réactivation (`bureau.member_suspensions`) (EB-022, [décision 0019](../docs/decisions/0019-suspension-des-membres.md)) ; test : `tests/202612302330_suspensions_membres_test.sql`                                                                                                                     |
| [`202612311200_audit_seances.sql`](migrations/202612311200_audit_seances.sql)                               | Domaine Séances (EB-025 à EB-033) : trigger d'audit sur 10 tables de `public`, vue `bureau.v_sessions`, tables `bureau.theme_votes` et `bureau.theme_vote_options` ([décision 0020](../docs/decisions/0020-domaine-seances.md)) ; test : `tests/202612311200_audit_seances_test.sql`                                                               |
| [`202612311500_annulations_seances.sql`](migrations/202612311500_annulations_seances.sql)                   | Raison, auteur et date d'annulation d'une séance (`bureau.session_cancellations`) ; `em_api` lit la raison et la date par `bureau.v_annulations_seances` (EB-025, [décision 0017](../docs/decisions/0017-vues-em-api.md) et [décision 0020](../docs/decisions/0020-domaine-seances.md)) ; test : `tests/202612311500_annulations_seances_test.sql` |
| [`202612312000_vitrine_commissions.sql`](migrations/202612312000_vitrine_commissions.sql)                   | Vitrine d'une commission (`bureau.commission_showcases`) ; `em_api` lit la vitrine et les objectifs par `bureau.v_vitrines_commissions` et `bureau.v_objectifs_commissions` (EB-024, [décision 0017](../docs/decisions/0017-vues-em-api.md)) ; test : `tests/202612312000_vitrine_commissions_test.sql`                                            |
| [`202612312100_awards.sql`](migrations/202612312100_awards.sql)                                             | La capacité `manage_awards` donne le droit `seances.awards` (`bureau.v_effective_rights`) ; trigger d'audit sur 5 tables des Awards et sur `public.guest_limit_exceptions` (EB-036, EB-035, [décision 0021](../docs/decisions/0021-awards.md)) ; test : `tests/202612312100_awards_test.sql`                                                       |
| [`202612312200_eb_api_retrait_presence.sql`](migrations/202612312200_eb_api_retrait_presence.sql)           | `eb_api` peut supprimer dans `public.session_attendances`, pour retirer une présence enregistrée à tort, scan compris (EB-029, [décision 0012](../docs/decisions/0012-role-eb-api.md)) ; test : `tests/202612312200_eb_api_retrait_presence_test.sql`                                                                                              |
| [`202612312300_salles_suppression_archivage.sql`](migrations/202612312300_salles_suppression_archivage.sql) | `eb_api` peut supprimer dans `public.locations`, pour une salle que rien n'utilise ; salles archivées dans `bureau.location_archives` (EB-030, [décision 0012](../docs/decisions/0012-role-eb-api.md) et [décision 0020](../docs/decisions/0020-domaine-seances.md)) ; test : `tests/202612312300_salles_suppression_archivage_test.sql`           |

La migration des schémas crée, dans une seule transaction et dans cet ordre :

1. l'extension `btree_gist` (périodes sans chevauchement) ;
2. les schémas `bureau` et `tresorerie` ;
3. le retrait de tout droit à `public`, `anon` et `authenticated` ;
4. les types énumérés de `tresorerie` utilisés par une colonne ;
5. les 13 tables de `bureau` et les 21 de `tresorerie`, avec la RLS activée sur chacune ;
6. les clés étrangères croisées et leurs index ;
7. le trigger `updated_at` et le trigger d'audit, posé aussi sur `public.users`, `public.commission_members`, `public.session_attendances` et `public.guest_decisions` ;
8. les garde-fous financiers ;
9. les 3 vues de `bureau` et les 9 de `tresorerie`.

**Prérequis** : la migration Alembic de l'Espace Membre (schéma v2) est passée avant. La migration EB a des clés étrangères vers `public.users`, `commissions`, `sessions` et `events`, et ses vues lisent `public.session_attendances`, `commission_members` et `event_registrations`.

## Ce que l'API doit poser à chaque transaction

Le trigger d'audit et les garde-fous lisent trois réglages de session. L'API les pose pour la transaction, avec `set_config(nom, valeur, true)` :

| Réglage             | Contenu                       | Obligatoire                                 |
| ------------------- | ----------------------------- | ------------------------------------------- |
| `app.actor_user_id` | `public.users.id` de l'auteur | non (vide = système)                        |
| `app.name`          | `em`, `eb` ou `system`        | non                                         |
| `app.reason`        | motif de la modification      | oui pour tout UPDATE d'une table tresorerie |

Erreurs levées par la base (`sqlerrm`) : `motif_obligatoire`, `suppression_interdite`, `exercice_cloture`, `audit_log_immuable`. Le détail est dans [la décision 0011](../docs/decisions/0011-audit-et-acces-em.md).

```mermaid
flowchart LR
  EM[API EM] -->|rôle em_api, filtre user_id| V[8 vues : 3 de tresorerie, 5 de bureau]
  EB[API EB] -->|rôle eb_api| T[tables bureau et tresorerie]
  T -->|trigger| A[bureau.audit_log]
  X[anon, authenticated] -. aucun droit, RLS sans règle .-> T
```

À retenir : seules les deux API touchent `bureau` et `tresorerie`. L'EM ne lit que 8 vues ([liste](../docs/decisions/0017-vues-em-api.md)) et filtre elle-même sur le membre connecté. Tout ce qui s'écrit passe par le trigger d'audit.

## Règles

- Mêmes règles que l'Espace Membre : [README, section « Migrations »](../README.md#migrations).
- Les migrations EB ne touchent au schéma `public` que pour des droits (grants) et les triggers d'audit de 22 tables (les 4 ci-dessus, `commissions` et `commission_permissions` depuis `202612302000_audit_commissions.sql`, `sessions`, `locations`, `themes`, `theme_proposal_windows`, `polls`, `poll_questions`, `poll_options`, `questionnaires`, `questionnaire_questions`, `questionnaire_options` depuis `202612311200_audit_seances.sql`, et `award_categories`, `award_candidates`, `award_settings`, `award_winners`, `user_award_wins` et `guest_limit_exceptions`, depuis `202612312100_awards.sql`) ; jamais pour créer ou modifier une table, une colonne ou une contrainte.
- Un fichier par évolution : `migrations/AAAAMMJJHHMM_description.sql`.
- Un fichier fusionné n'est **jamais modifié** : une correction est une nouvelle migration.
- Chaque nouvelle table : RLS activée, trigger `updated_at`, trigger d'audit, `created_at`, `updated_at`. Les règles RLS par droit du module viendront avec EB-007 ; d'ici là, la RLS est activée sans règle (tout accès direct est refusé).
- Chaque nouvelle table utilisée par l'EB (dans `bureau`, `tresorerie` ou `public`) reçoit ses droits pour `eb_api` dans la même migration, d'après `qui_ecrit_quoi.csv` : SELECT, et INSERT, UPDATE si l'EB l'écrit. Jamais DELETE sans décision (trois exceptions : `public.push_subscriptions`, `public.session_attendances` et `public.locations`, [décision 0012](../docs/decisions/0012-role-eb-api.md)).
- Chaque nouvelle vue est en `security_invoker = true`. Seules exceptions : les 8 vues lues par l'EM ([décision 0017](../docs/decisions/0017-vues-em-api.md)).
- Chaque nouvelle fonction : `revoke execute ... from public` dans la même migration (Postgres l'ouvre à tous par défaut).
- Chaque nouvelle table `tresorerie` reçoit aussi les triggers `refuse_delete`, `refuse_truncate` et `require_reason`.
- Une suppression ou un renommage de colonne se fait en **deux pull requests** : la première ajoute la nouvelle colonne et migre les données, la seconde retire l'ancienne une fois le code qui la lisait fusionné et déployé.
- Aucune donnée réelle dans les tests.

## Tester en local

Le script [`tests/run_sql_tests.sh`](tests/run_sql_tests.sh) passe les migrations de l'EM, celles de l'EB, puis tous les tests, sur un Postgres 17 jetable. La CI lance le même script (job `sql`). Mode d'emploi : [`tests/README.md`](tests/README.md).

## Appliquer en dev et en production

Procédure pas à pas (`npx supabase@3.8.0 link`, `db push --remote --dry-run`, `db push --remote`, requête de contrôle) et règles communes avec l'Espace Membre : [README, section « Migrations »](../README.md#migrations). Sans `--remote`, la CLI Supabase vise la base locale.
