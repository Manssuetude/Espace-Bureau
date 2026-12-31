# 0011 · Journal d'audit par trigger et accès de l'EM aux vues

- **Statut :** acceptée ; la connexion de l'API EB est remplacée par la
  [décision 0012](0012-role-eb-api.md) (rôle `eb_api`), celle de l'API EM par la
  [décision 0017](0017-vues-em-api.md) (rôle `em_api`)
- **Date :** 2026-12-24
- **Décideurs :** Wilfried

## Contexte

Les schémas `bureau` et `tresorerie` sont créés par une seule migration
(`supabase/migrations/202612231200_schemas_bureau_tresorerie.sql`, EB-004, EB-007, EB-012). Il
faut tracer chaque modification (auteur, app, avant, après, motif), y compris celles que l'EM fait
sur les tables sensibles de `public`. L'EM doit aussi lire la situation de cotisation du membre
connecté et la page Bureau, sans voir le reste de `bureau` ni de `tresorerie`. Les deux API se
connectent à la base avec le rôle `postgres`, et non avec les rôles `anon` ou `authenticated` de
Supabase.

## Décision

**Audit.** Un seul journal, `bureau.audit_log`, alimenté par un trigger générique
`bureau.audit_row()`. Il est posé sur toutes les tables `bureau` et `tresorerie`, et sur
`public.users`, `public.commission_members`, `public.session_attendances` et
`public.guest_decisions`. Depuis EB-010 (30/12/2026), il l'est aussi sur `public.commissions` et
`public.commission_permissions` : l'EB les modifie, et une capacité donne des droits dans l'EM.
Depuis EB-025 (31/12/2026), il l'est sur 10 tables du domaine Séances, jamais sur les inscriptions,
les votes ni les réponses ([décision 0020](0020-domaine-seances.md)). Depuis EB-036 (31/12/2026), il l'est sur
5 tables des Awards et sur `public.guest_limit_exceptions` ([décision 0021](0021-awards.md)).
Chaque API pose trois réglages pour la transaction, avec
`set_config(nom, valeur, true)` :

| Réglage             | Contenu                       | Colonne du journal |
| ------------------- | ----------------------------- | ------------------ |
| `app.actor_user_id` | `public.users.id` de l'auteur | `actor_user_id`    |
| `app.name`          | `em`, `eb` ou `system`        | `app`              |
| `app.reason`        | motif de la modification      | `reason`           |

```mermaid
sequenceDiagram
  participant API as API (EM ou EB)
  participant T as Table
  participant A as bureau.audit_log
  API->>API: set_config app.actor_user_id, app.name, app.reason
  API->>T: INSERT, UPDATE ou DELETE
  T->>T: garde-fous tresorerie (motif, suppression, exercice clôturé)
  T->>A: trigger audit_row : avant, après, auteur, motif
```

À retenir : l'API ne remplit jamais le journal elle-même. Elle dit seulement qui agit, depuis
quelle app et pourquoi. La base écrit le reste, dans la même transaction.

**Garde-fous financiers en base**, sur toutes les tables `tresorerie` :

- DELETE et TRUNCATE refusés (`suppression_interdite`) : on annule avec un motif ;
- UPDATE refusé sans `app.reason` (`motif_obligatoire`) ;
- sur `mouvement` et `frais_bancaire`, écriture refusée sur un exercice clôturé
  (`exercice_cloture`).

**Accès de l'EM.** Aucun droit pour `anon`, `authenticated` ni `public` sur `bureau` et
`tresorerie`. La RLS est activée sur chaque table, sans règle : tout accès direct par l'API de
données Supabase est refusé. Les règles par droit viendront avec EB-007. L'API EM lit
`tresorerie.v_situation_membre`, `tresorerie.v_mois_dus`, `tresorerie.v_historique_cotisations`
et `bureau.v_public_bureau` avec le rôle `em_api` (depuis EB-108,
[décision 0017](0017-vues-em-api.md) ; avec `postgres` auparavant). Ces vues exposent `user_id` sans filtre :
**l'API EM filtre elle-même sur le membre connecté**. Elle ne lit rien d'autre de `bureau` ni de
`tresorerie`.

## Options écartées

- Journal écrit par le code de chaque API : risque d'oubli, et l'EM devrait dupliquer la logique.
- Clés étrangères sur `audit_log.actor_user_id` et `target_user_id` : l'audit d'un DELETE sur
  `public.users` échouerait, et le journal bloquerait la suppression d'une fiche.
- Vues filtrées en base sur `auth.uid()` : l'EM n'utilise pas Supabase Auth et se connecte avec
  `postgres`.
- Règles RLS par droit dès maintenant : les codes des parties de module ne sont pas encore
  définis (EB-007).

## Conséquences

- Toute écriture sur `tresorerie` doit poser `app.reason`, y compris les écritures automatiques
  (webhook Stripe, tâche planifiée) : par exemple `webhook stripe payment_intent.succeeded`.
- Une commission de `public` ne peut pas être supprimée si une ligne de `tresorerie` la référence
  avec `ON DELETE SET NULL` sans motif posé : les commissions s'archivent, elles ne se suppriment
  pas.
- `password_hash` n'est jamais recopié dans le journal. Le reste de la ligne l'est, y compris des
  données personnelles (`emergency_contact`) : le journal n'est lisible que par l'admin de l'EB.
- Le filtrage des 4 vues lues par l'EM est une règle de l'API EM : il doit avoir un test côté EM.
- Le motif n'est pas exigé en base sur les tables `bureau` (changements de statut) : l'API EB le
  vérifie.
