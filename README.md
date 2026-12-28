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
pip install -r requirements-dev.txt && cp .env.example .env   # DATABASE_URL : eb_api, base de dev (Bitwarden)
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

## Environnements

Même modèle que l'Espace Membre : deux projets Vercel séparés (front et API), `develop` déployée
en Preview sur les domaines de dev, `main` en Production. Pas de préprod
([décision 0009](docs/decisions/0009-pas-de-preprod.md)).

|                            | Dev                                        | Prod (plus tard)                 |
| -------------------------- | ------------------------------------------ | -------------------------------- |
| Branche Git                | `develop`                                  | `main`                           |
| Environnement Vercel       | Preview, branche `develop`                 | Production                       |
| Front (`web/`)             | `https://dev.bureau.manssuetude.com`       | `https://bureau.manssuetude.com` |
| API (`api/`)               | `https://api-dev.bureau.manssuetude.com`   | à définir                        |
| Base Supabase              | `manssuetude-dev` (`jntenxczjjdrvcbwpylh`) | `espace-membre` (production)     |
| Rôle de connexion          | `eb_api` (transaction pooler, port 6543)   | `eb_api`                         |
| `ENVIRONMENT`              | `development`                              | `production`                     |
| Connexion des utilisateurs | code mail (EB-006, à venir)                | Google `@manssuetude.com`        |
| Région des fonctions       | `dub1` (Dublin), dans `vercel.json`        | `dub1`                           |

Toutes les variables, leur rôle et leur caractère secret sont décrits dans
[`api/.env.example`](api/.env.example) et [`web/.env.example`](web/.env.example). Aucun secret
n'est dans le dépôt : ils vivent dans Vercel et dans Bitwarden.

L'API refuse de démarrer si `DATABASE_URL` se connecte avec `postgres`, ou si
`ENVIRONMENT=development` et que l'URL vise le projet de production
([décision 0012](docs/decisions/0012-role-eb-api.md)). `GET /health` (et `/api/v1/health`)
renvoie `{"status": "ok", "database": "ok"}` quand l'API lit `bureau` et `tresorerie`, sinon un
code 503 sans détail.

### Mettre en place la dev (une fois, par Wilfried)

À faire **dans cet ordre**, après la fusion dans `develop` de la PR qui contient
`supabase/migrations/202612281200_role_eb_api.sql`.

**1. Appliquer la migration `eb_api` sur la base de dev** (CLI figée, voir « Migrations ») :

```bash
git switch develop && git pull
npx supabase@3.8.0 link --project-ref jntenxczjjdrvcbwpylh
npx supabase@3.8.0 db push --remote --dry-run   # une seule migration attendue : 202612281200_role_eb_api.sql
npx supabase@3.8.0 db push --remote
npx supabase@3.8.0 migration list --remote      # 202612281200 apparaît côté distant
```

Facultatif : coller [`supabase/tests/202612281200_role_eb_api_test.sql`](supabase/tests/202612281200_role_eb_api_test.sql)
dans l'éditeur SQL de la dev. Il ne laisse aucune donnée et chaque contrôle affiche `OK`.

**2. Poser le mot de passe d'`eb_api`.**

Générer un mot de passe sur votre poste :

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

Dans l'éditeur SQL du projet `manssuetude-dev`, dans un nouvel onglet, lancer :

```sql
alter role eb_api with password '<mot de passe généré>';
```

Puis **supprimer cet onglet** de l'éditeur SQL : Supabase garde le texte des requêtes.

Ranger dans **Bitwarden**, entrée « EB dev · eb_api (manssuetude-dev) » :

- le mot de passe ;
- la `DATABASE_URL` complète. Hôte et port se lisent dans Supabase > Connect > Transaction
  pooler :

  ```
  postgresql://eb_api.jntenxczjjdrvcbwpylh:<mot de passe>@<hôte du transaction pooler>:6543/postgres
  ```

Le mot de passe généré ne contient que des lettres, des chiffres, `-` et `_` : rien à encoder
dans l'URL. Facultatif : mettre cette URL dans `api/.env`, lancer
`uvicorn app.main:app --reload` puis `curl http://127.0.0.1:8000/health`.

**3. Créer le projet Vercel de l'API**, dans l'équipe Vercel de Manssuétude (celle des projets
EM) :

1. Add New > Project > importer `Manssuetude/Espace-Bureau`. Nom : `espace-bureau-api`.
2. **Root Directory** : `api`. Framework Preset : FastAPI (détecté, sinon Other). Ne rien changer
   aux commandes de build.
3. Avant le premier déploiement, ouvrir Environment Variables et saisir les variables du tableau
   ci-dessous. Pour chacune : environnement **Preview** seulement, champ **branche** = `develop`.
   Si le projet est déjà créé : Settings > Environment Variables.

   | Variable       | Valeur                                           | Sensitive |
   | -------------- | ------------------------------------------------ | --------- |
   | `ENVIRONMENT`  | `development`                                    | non       |
   | `DATABASE_URL` | l'URL rangée dans Bitwarden (étape 2)            | **oui**   |
   | `CORS_ORIGINS` | `https://dev.bureau.manssuetude.com`             | non       |
   | `WEB_BASE_URL` | `https://dev.bureau.manssuetude.com`             | non       |
   | `TIMEZONE`     | `Europe/Paris`                                   | non       |
   | `CRON_SECRET`  | générée comme à l'étape 2, rangée dans Bitwarden | **oui**   |

   Ne pas saisir en dev : `RESEND_*`, `STRIPE_*` (pas encore utilisées), `GOOGLE_*` (pas de
   connexion Google en dev).

4. Settings > Git > **Production Branch** : `main`. Chaque push sur `develop` crée un déploiement
   Preview.
5. Settings > **Deployment Protection** > Vercel Authentication : **désactivé**. Sinon les
   adresses de dev demandent une connexion Vercel, et `/health` ne répond pas.
6. Settings > **Domains** > Add : `api-dev.bureau.manssuetude.com`. Environnement :
   **Preview**, branche `develop`. Noter l'enregistrement DNS que Vercel affiche.
7. Settings > Functions : vérifier que la région est Dublin (`dub1`), donnée par `api/vercel.json`.

**4. Créer le projet Vercel du front**, même équipe :

1. Add New > Project > importer `Manssuetude/Espace-Bureau`. Nom : `espace-bureau-web`.
2. **Root Directory** : `web`. Framework Preset : Vite (détecté). Build : `npm run build`,
   sortie : `dist` (valeurs par défaut).
3. Variable, environnement **Preview**, branche `develop` :
   `VITE_API_BASE_URL` = `https://api-dev.bureau.manssuetude.com` (non sensible). Elle est lue
   au moment du build : après toute modification, redéployer.
4. Settings > Git > Production Branch : `main`.
5. Settings > Deployment Protection > Vercel Authentication : **désactivé**.
6. Settings > Domains > Add : `dev.bureau.manssuetude.com`. Environnement **Preview**, branche
   `develop`. Noter l'enregistrement DNS affiché.

**5. Ajouter les enregistrements DNS**, chez l'hébergeur DNS de `manssuetude.com` :

| Type    | Nom              | Valeur                                                           |
| ------- | ---------------- | ---------------------------------------------------------------- |
| `CNAME` | `dev.bureau`     | la valeur affichée par Vercel pour `dev.bureau…` (étape 4.6)     |
| `CNAME` | `api-dev.bureau` | la valeur affichée par Vercel pour `api-dev.bureau…` (étape 3.6) |

Vercel affiche une cible propre au projet (par exemple `cname.vercel-dns.com` ou
`xxxx.vercel-dns-0xx.com`) : recopier exactement la sienne. Attendre que les deux domaines
passent à « Valid Configuration » dans Vercel : le certificat HTTPS est créé tout seul.

**6. Déployer `develop`** : si les variables ont été saisies après le premier déploiement de
`develop`, Deployments > dernier déploiement de `develop` > Redeploy, sur les deux projets.

**7. Vérifier** :

```bash
curl -s https://api-dev.bureau.manssuetude.com/health
# attendu : {"status":"ok","database":"ok"}

curl -s -o /dev/null -D - -H "Origin: https://dev.bureau.manssuetude.com" \
  https://api-dev.bureau.manssuetude.com/health | grep -i access-control-allow-origin
# attendu : access-control-allow-origin: https://dev.bureau.manssuetude.com
```

Puis ouvrir `https://dev.bureau.manssuetude.com` : la page d'accueil s'affiche.

**En cas d'échec**, lire les logs de la fonction dans Vercel (projet `espace-bureau-api` >
Logs) :

- `Démarrage refusé : … production` : `DATABASE_URL` vise le projet de production. La corriger.
- `Démarrage refusé : … postgres` : l'URL utilise `postgres` au lieu d'`eb_api`.
- `santé : base injoignable (OperationalError)` : mot de passe, hôte ou port faux, ou mot de passe
  d'`eb_api` pas encore posé. Vérifier le port 6543 et l'utilisateur
  `eb_api.jntenxczjjdrvcbwpylh`.
- Code 401 ou page de connexion Vercel : la protection des déploiements est encore active (étape
  3.5 ou 4.5).
- Le front affiche une page blanche : `VITE_API_BASE_URL` manque dans le Preview de `develop`.
  La saisir, puis redéployer.

Les autres branches poussées sur GitHub ont aussi un déploiement Preview, sans variables : leur
API répond `503` à `/health` et leur front ne démarre pas. C'est voulu. Seule `develop` est la
dev.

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
