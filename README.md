# Espace Bureau

Application de gestion du Bureau de l'association Manssuétude : accès et droits, séances et
événements, intégration, secrétariat, annonces, pilotage, trésorerie, engagement, projets.

## Place dans le Manssuétude Workspace

Le Manssuétude Workspace est composé de deux applications développées en parallèle, mises en
production le même jour, qui partagent une seule base Supabase :

- **EM, Espace Membre** (dépôt `Manssuetude/espace-membre`) : ce que voit et fait un membre. Elle
  possède le schéma `public` (migrations Alembic).
- **EB, Espace Bureau** (ce dépôt) : tout ce que fait le Bureau. Elle possède les schémas `bureau`
  et `tresorerie`.

Chaque action est codée dans une seule des deux applications : celle qui correspond à qui l'exécute
(le membre ou le Bureau), jamais dupliquée.

Besoin complet : [CDC EB v6](https://docs.google.com/document/d/1EowPXGnUQRkTLvzs_KU83Y9NkAFKCxUOx9iHrjEeKGs/edit).
Découpage du travail : [backlog](https://docs.google.com/spreadsheets/d/1Tetfd3cV0ZIY6Fl_vH0OW929VuKNFaqWArpgcHeF3aI/edit) (identifiants `EB-xxx`, `COM-xxx`, `EM-xxx`).

## Démarrer en local

Prérequis : Node 22, Python 3.12, un compte `@manssuetude.com`, l'accès à la base de **dev**
(projet Supabase `manssuetude-dev`, partagé avec l'Espace Membre ; jamais la production en local).

```bash
npm install                                   # hooks Git (Husky)

cd web && npm install && cp .env.example .env.local
npm run dev                                   # http://localhost:5173

cd ../api && python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && cp .env.example .env
uvicorn app.main:app --reload                 # http://localhost:8000/docs
```

## Organisation du dépôt

| Dossier                | Contenu                                                                       |
| ---------------------- | ----------------------------------------------------------------------------- |
| `web/`                 | Écrans : React 18, TypeScript strict, Vite. Lit et écrit uniquement via l'API |
| `api/`                 | API Python : FastAPI. Un dossier par module, toutes les écritures métier      |
| `supabase/migrations/` | Migrations SQL des schémas `bureau` et `tresorerie`                           |
| `docs/`                | Architecture, conventions, modules, décisions, journal                        |
| `.github/`             | CI, modèle de PR                                                              |

## Migrations

La base est partagée par deux applications. L'Espace Membre gère le schéma `public` avec Alembic.
L'Espace Bureau (ce dépôt) gère les schémas `bureau` et `tresorerie` avec des fichiers SQL dans
[`supabase/migrations/`](supabase/migrations/). La référence du schéma commun est
[`docs/schema-workspace/`](docs/schema-workspace/README.md). Ce que contient la migration, les
réglages de session posés par l'API et le test local sont dans
[`supabase/README.md`](supabase/README.md).

### Règles

Les règles sont **les mêmes que celles de l'Espace Membre** :
[EM, README, section « Migrations »](https://github.com/Manssuetude/espace-membre/blob/develop/README.md#migrations).
En résumé : toute modification de schéma passe par une migration dans une PR, jamais à la main
dans Supabase ; une table partagée ne change pas sans l'accord des deux équipes ; une migration
déjà appliquée n'est jamais modifiée ; supprimer ou renommer une colonne prend deux PR ; pour une
évolution sur les deux dépôts, **EM d'abord, puis EB**.

Règle propre à l'EB : **les migrations EB ne touchent au schéma `public` que pour des droits
(grants) et les triggers d'audit des 4 tables sensibles** (`users`, `commission_members`,
`session_attendances`, `guest_decisions`, voir la
[décision 0011](docs/decisions/0011-audit-et-acces-em.md)). Elles ne créent ni ne modifient jamais
une table, une colonne ou une contrainte de `public` : si une migration EB en a besoin, l'évolution
se fait d'abord dans l'EM, par Alembic.

Fichier : `supabase/migrations/AAAAMMJJHHMM_description.sql`, une seule transaction, testé en local
avec son script de `supabase/tests/` avant la PR.

### Appliquer en dev

L'auteur applique sa migration sur la base de dev **après la fusion de sa PR dans `develop`**, pas
avant (la base de dev reflète `develop`). La CLI Supabase vise la base **locale** par défaut :
`--remote` est obligatoire pour viser le projet lié.

Version de la CLI Supabase : **3.8.0** (`npx supabase@3.8.0`), utilisée dans toutes les commandes
ci-dessous et dans [`supabase/README.md`](supabase/README.md). Pour changer de version, tester la
procédure sur la dev puis mettre à jour ce numéro ici.

```bash
git switch develop && git pull

# 1. Lier le dépôt au projet de dev (une fois par poste ; demande le mot de passe de la base)
npx supabase@3.8.0 link --project-ref jntenxczjjdrvcbwpylh

# 2. Lister ce qui va partir, sans rien appliquer : seules les nouvelles migrations doivent
#    apparaître. Si une migration déjà appliquée réapparaît, s'arrêter et prévenir Wilfried.
npx supabase@3.8.0 db push --remote --dry-run

# 3. Appliquer
npx supabase@3.8.0 db push --remote

# 4. Vérifier que la migration figure dans l'historique de la base de dev
npx supabase@3.8.0 migration list --remote
```

5. Lancer la requête de contrôle dans l'éditeur SQL du projet de dev (lecture seule). Seules les
   lignes « compte objets » doivent sortir ; toute autre ligne est un écart à corriger :

```sql
select 'table sans RLS' as controle, n.nspname || '.' || c.relname as objet
from pg_class c join pg_namespace n on n.oid = c.relnamespace
where n.nspname in ('bureau', 'tresorerie') and c.relkind = 'r' and not c.relrowsecurity
union all
select 'droit ouvert', table_schema || '.' || table_name || ' -> ' || grantee
from information_schema.role_table_grants
where table_schema in ('bureau', 'tresorerie') and grantee in ('anon', 'authenticated', 'PUBLIC')
union all
select 'trigger audit absent', 'public.' || t
from unnest(array['users', 'commission_members', 'session_attendances', 'guest_decisions']) t
where not exists (
  select 1 from pg_trigger g join pg_class c on c.oid = g.tgrelid
  where g.tgname = 'audit_row' and c.relnamespace = 'public'::regnamespace and c.relname = t
)
union all
select 'compte objets', n.nspname || ' : ' || count(*) filter (where c.relkind = 'r') || ' tables, '
       || count(*) filter (where c.relkind = 'v') || ' vues'
from pg_class c join pg_namespace n on n.oid = c.relnamespace
where n.nspname in ('bureau', 'tresorerie') group by n.nspname;
```

Après EB-004, les comptes attendus sont `bureau : 13 tables, 3 vues` et
`tresorerie : 21 tables, 9 vues`. Une migration qui ajoute des tables ou des vues met ces chiffres à
jour dans la même PR.

**En cas d'échec :**

- La migration tourne dans une transaction : en cas d'erreur, tout est annulé et la base reste
  dans son état de départ. Le vérifier avec `npx supabase@3.8.0 migration list --remote`.
- Lire l'erreur. Le plus souvent : un objet de `public` attendu par la migration manque (migration
  EM pas encore appliquée), ou des données existantes violent une nouvelle contrainte.
- **Ne pas** modifier la migration fusionnée, **ne pas** corriger la base à la main, **ne pas**
  marquer la migration comme appliquée (`migration repair`).
- Corriger dans une nouvelle PR (nouvelle migration), prévenir Wilfried, puis recommencer.

### Production

Les migrations de production sont appliquées **uniquement par Wilfried, le jour de la mise en
production**, à la fusion de `develop` dans `main`, après la migration EM. **Aucun développeur
n'applique de migration en prod.** Sauvegarde, puis répétition complète sur une copie jetable
(migration EM, migration EB, scripts de reprise, contrôles), puis même séquence sur la production.
Pas de préprod : voir [`docs/decisions/0009-pas-de-preprod.md`](docs/decisions/0009-pas-de-preprod.md).

## Branches, commits et pull requests

Conventions communes à l'EM et à l'EB : [`CONTRIBUTING.md`](CONTRIBUTING.md). En bref : `main`
(production), `develop` (dev, cible de toutes les PR), `feature/<ID>-court` et `fix/<ID>-court`
depuis `develop` ; commits `type(ID): message`, sans `Co-Authored-By`.

## Documentation

Point d'entrée pour toute IA de code et tout nouveau développeur : [`AGENTS.md`](AGENTS.md).
