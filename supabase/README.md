# Migrations des schémas « bureau » et « tresorerie »

> Toute évolution de la base de l'Espace Bureau passe par un fichier de ce dossier. Le schéma `public` (Espace Membre, Alembic) n'est jamais modifié ici : on y pose seulement les triggers d'audit.

La référence du schéma est [`docs/schema-workspace/`](../docs/schema-workspace/README.md) (dictionnaire, qui écrit quoi, valeurs). En cas d'écart avec `docs/modules/tresorerie/`, c'est elle qui fait foi.

## Migrations

| Fichier                                                                                               | Contenu                                                              |
| ----------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------- |
| [`202612231200_schemas_bureau_tresorerie.sql`](migrations/202612231200_schemas_bureau_tresorerie.sql) | Schémas `bureau` et `tresorerie` au complet (EB-004, EB-007, EB-012) |

La migration crée, dans une seule transaction et dans cet ordre :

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
  EM[API EM] -->|rôle postgres, filtre user_id| V[4 vues : v_situation_membre, v_mois_dus, v_historique_cotisations, v_public_bureau]
  EB[API EB] -->|rôle postgres| T[tables bureau et tresorerie]
  T -->|trigger| A[bureau.audit_log]
  X[anon, authenticated] -. aucun droit, RLS sans règle .-> T
```

À retenir : seules les deux API touchent `bureau` et `tresorerie`. L'EM ne lit que 4 vues et filtre elle-même sur le membre connecté. Tout ce qui s'écrit passe par le trigger d'audit.

## Règles

- Un fichier par évolution : `migrations/AAAAMMJJHHMM_description.sql`.
- Un fichier fusionné n'est **jamais modifié** : une correction est une nouvelle migration.
- Chaque nouvelle table : RLS activée, trigger `updated_at`, trigger d'audit, `created_at`, `updated_at`. Les règles RLS par droit du module viendront avec EB-007 ; d'ici là, la RLS est activée sans règle (tout accès direct est refusé).
- Chaque nouvelle table `tresorerie` reçoit aussi les triggers `refuse_delete`, `refuse_truncate` et `require_reason`.
- Une suppression ou un renommage de colonne se fait en **deux pull requests** : la première ajoute la nouvelle colonne et migre les données, la seconde retire l'ancienne une fois le code qui la lisait fusionné et déployé.
- Toujours lancer d'abord sur la base de dev, jamais directement sur la production.
- Aucune donnée réelle dans les tests.

## Tester en local

Sur un Postgres local (16 ou plus) où les tables de `public` existent :

```bash
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/migrations/202612231200_schemas_bureau_tresorerie.sql
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/tests/202612231200_schemas_bureau_tresorerie_test.sql
```

Le test tourne dans une transaction annulée, avec des données fictives. Il vérifie : RLS sur chaque table, aucun droit pour `anon` et `authenticated`, trigger d'audit, motif obligatoire, suppression refusée, exercice clôturé, commission obligatoire pour une dépense, répartition des paiements (RG-04), journal immuable. Chaque contrôle affiche `OK` ; le premier échec arrête le script avec `ECHEC`.

## Appliquer en dev

```bash
supabase link --project-ref <ref du projet de dev>
supabase db push --dry-run
supabase db push
```

Puis vérifier, dans l'éditeur SQL du projet :

```sql
select n.nspname as schema, c.relname as table_sans_rls
from pg_class c
join pg_namespace n on n.oid = c.relnamespace
where n.nspname in ('bureau', 'tresorerie') and c.relkind = 'r' and not c.relrowsecurity;
```

Aucune ligne attendue. En production : uniquement après fusion dans `main`, après une répétition sur une copie jetable (décision 0009).
