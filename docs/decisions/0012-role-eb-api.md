# 0012 · Rôle eb_api pour la connexion de l'API Espace Bureau

- **Statut :** acceptée ; remplace, pour l'API EB seulement, la phrase de la décision 0011 sur le
  rôle `postgres`
- **Date :** 2026-12-28
- **Décideurs :** Wilfried

## Contexte

La décision 0011 notait que les deux API se connectaient avec le rôle `postgres`. `postgres` peut
tout faire, y compris supprimer une table ou lire `public.otps` : une faille de l'API EB, ou une
erreur de configuration, n'aurait aucune limite. L'API EB doit se connecter avec un rôle qui n'a
que les droits du tableau `qui_ecrit_quoi.csv` (EB-002).

Deux contraintes : la RLS est activée sans règle sur les tables `bureau` et `tresorerie` (EB-004)
et sur les tables v2 de `public` (EM) ; et l'EB ne pose sur `public` que des droits et les
triggers d'audit, jamais de règle RLS (README, section « Migrations »). Un rôle ordinaire ne
verrait donc aucune ligne.

## Décision

Un rôle `eb_api` (`supabase/migrations/202612281200_role_eb_api.sql`) :

- `login bypassrls`, sans `createrole`, `createdb` ni superutilisateur ; 20 connexions au plus ;
  `statement_timeout` de 15 s ;
- SELECT, INSERT, UPDATE sur ce que l'EB écrit ; SELECT sur ce qu'il lit seulement, dont
  `bureau.audit_log` ; rien sur les 8 tables propres à l'EM (`otps`, `books`, `book_*`,
  `calendar_feeds`, `alembic_version`) ;
- **aucun DELETE ni TRUNCATE** : l'historique remplace la suppression, et chaque besoin futur passe
  par une migration ;
- mot de passe jamais dans le dépôt : posé à la main après la migration, rangé dans Bitwarden.

L'API refuse de démarrer si `DATABASE_URL` utilise l'utilisateur `postgres`, ou si
`ENVIRONMENT=development` et que l'URL vise le projet de production. Elle passe par le transaction
pooler Supabase (port 6543), sans pool côté API ni requêtes préparées.

```mermaid
flowchart LR
  API[API EB sur Vercel] -->|eb_api, transaction pooler 6543| DB[(Base Supabase)]
  DB --> B[bureau, tresorerie : select, insert, update]
  DB --> P[public : droits du tableau qui écrit quoi]
  DB -. refusé .-> X[DELETE, TRUNCATE, otps, books, DDL]
  R[anon, authenticated] -. RLS sans règle, aucun droit .-> DB
```

À retenir : la RLS arrête les rôles de l'API de données Supabase ; `eb_api` la traverse, mais ses
droits sont limités table par table. Le rôle `postgres` reste réservé aux migrations.

## Options écartées

- Garder `postgres` : aucune limite en cas de faille.
- Règles RLS « `to eb_api using (true)` » sur chaque table : impossible sur `public` sans
  modifier le schéma de l'EM ; et sur `bureau` et `tresorerie`, elles n'ajoutent rien tant que les
  règles par droit d'EB-007 n'existent pas.
- Session pooler (port 5432, choix de l'EM) : chaque fonction Vercel garderait une connexion de
  session ; le mode transaction les partage mieux.

## Conséquences

- Une table ajoutée par l'EM et utilisée par l'EB n'est pas accessible tant qu'une migration EB ne
  lui donne pas ses droits. Le tableau `qui_ecrit_quoi.csv` est mis à jour dans la même PR.
- Inversement, une table qui passe à l'EM perd ses droits d'écriture par une migration EB, par
  exemple le plan de séance et les groupes de travail (`202612282000_eb_api_retrait_plan_seance.sql`,
  décision du 28/12).
- Un besoin de DELETE (par exemple remplacer les cibles d'une annonce) se discute et passe par une
  migration.
- Les droits sont au niveau de la table : la limite par colonne (par exemple, l'EB ne modifie que
  le rôle et le statut dans `public.users`) reste vérifiée par l'API.
- Les réglages `app.*` sont posés avec `set_config(..., true)` : ils valent pour la transaction et
  restent compatibles avec le mode transaction du pooler.
- L'API EM n'est pas concernée : elle garde sa propre connexion.
- Trois exceptions, et aucune autre : DELETE sur `public.push_subscriptions` (EB-016,
  [décision 0018](0018-notifications-appareils.md)) et, depuis le 31/12/2026, sur `public.session_attendances`
  (EB-029), pour retirer une présence enregistrée à tort, scan du QR compris. L'API demande une raison, et la ligne supprimée
  reste dans `bureau.audit_log`. Même chose, le même jour, sur `public.locations` (EB-030), pour une salle
  qu'aucune séance ni aucun événement n'utilise : la base viderait sinon sans prévenir le lieu de ses séances.
- Sur `public.invitation_requests`, UPDATE sur 4 colonnes seulement (`status`, `reviewed_by`, `reviewed_at`,
  `updated_at`, EB-112) : la demande reste celle du membre, l'EB n'écrit que la réponse.
