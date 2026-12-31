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

De zéro à l'application qui tourne, en une heure environ.

### 1. Prérequis

| Outil         | Version                                     | Vérifier         |
| ------------- | ------------------------------------------- | ---------------- |
| Git           | récente                                     | `git --version`  |
| Node.js       | 22 ou plus                                  | `node -v`        |
| Python        | **3.12** exactement                         | `python3.12 -V`  |
| PostgreSQL 17 | seulement pour les tests qui ont une base   | `psql --version` |
| GitHub CLI    | facultatif, pour les PR et les déploiements | `gh --version`   |

À demander à Wilfried : l'accès en écriture au dépôt GitHub, une adresse `@manssuetude.com`, et les valeurs des
variables de dev (étape 3), transmises par Bitwarden. Jamais par chat ni par mail.

Sous Windows, travailler dans WSL : les commandes ci-dessous sont écrites pour macOS et Linux.

### 2. Installer

```bash
git clone https://github.com/Manssuetude/Espace-Bureau.git && cd Espace-Bureau
git switch develop
npm install                                    # hooks Git et formatage de la documentation

cd web && npm install && cp .env.example .env.local && cd ..

cd api && python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && cp .env.example .env && cd ..
```

### 3. Remplir les variables

`web/.env.local` reste tel quel. Dans `api/.env`, remplir ces lignes et laisser les autres vides :

| Variable                | En local                                                                             |
| ----------------------- | ------------------------------------------------------------------------------------ |
| `ENVIRONMENT`           | `development`                                                                        |
| `DATABASE_URL`          | demande la valeur à Wilfried (base de dev, rôle `eb_api`)                            |
| `AUTH_SECRET`           | propre à ton poste : `python3 -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `SESSION_COOKIE_SECURE` | `false`                                                                              |

La base est celle de **dev**, partagée avec l'Espace Membre et avec toute l'équipe : ce que tu y écris, les autres le
voient. Jamais la production en local ; l'API refuse de démarrer si l'URL la vise. Toutes les variables sont décrites
dans [`api/.env.example`](api/.env.example) et [`web/.env.example`](web/.env.example).

### 4. Lancer

Dans deux terminaux :

```bash
cd api && source .venv/bin/activate && uvicorn app.main:app --reload   # http://localhost:8000/api/docs
cd web && npm run dev                                                  # http://localhost:5173
```

<http://localhost:8000/api/health> répond `{"status":"ok","database":"ok"}`. En local, Vite relaie `/api` vers uvicorn :
le front et l'API sont sur la même adresse, comme sur Vercel.

### 5. Se connecter

Ouvrir <http://localhost:5173/connexion> et saisir une adresse qui a accès à l'EB. Sans clé Resend, aucun mail ne part :
**le code s'affiche dans la console d'uvicorn** (`[mail] Ton code de connexion…`). Comptes fictifs prêts à l'emploi, un
par profil de droits :

| Adresse                           | Rôle                    |
| --------------------------------- | ----------------------- |
| `dev+tresorerie@manssuetude.com`  | Trésorier               |
| `dev+integration@manssuetude.com` | Responsable Intégration |
| `dev+secretariat@manssuetude.com` | Secrétaire              |

Pour que ta propre adresse ait accès à l'EB de dev, demander à Wilfried.

### 6. Lancer les tests

```bash
cd web && npm run typecheck && npm run lint && npm run format:check && npm test && npm run build
cd api && source .venv/bin/activate && ruff check . && ruff format --check . && pytest
npm run docs:check                             # à la racine
```

Ces tests n'utilisent ni la base de dev ni un secret. Sans base, `pytest` saute les fichiers `test_*_db.py` : ils
tournent dans la CI, ou en local sur un Postgres jetable avec les migrations
([`supabase/tests/README.md`](supabase/tests/README.md)).

### 7. Données de test

La base de dev contient déjà des personnes, des séances, des sondages et des questionnaires fictifs, reconnaissables à
leur titre « [Jeu de test] » et à leurs adresses `jeu.…@exemple.test`. Voir
[« Remplir la base de dev d'un jeu de test »](#remplir-la-base-de-dev-dun-jeu-de-test).

### Problèmes fréquents

| Symptôme                                            | Cause et solution                                                                   |
| --------------------------------------------------- | ----------------------------------------------------------------------------------- |
| Le commit échoue sur `ruff`                         | `api/.venv` absent : étape 2                                                        |
| `Démarrage refusé : …`                              | `DATABASE_URL` vise la production ou l'utilisateur `postgres` : reprendre l'étape 3 |
| `503 connexion_indisponible`                        | `AUTH_SECRET` vide : étape 3                                                        |
| Connecté, puis aussitôt déconnecté (Safari surtout) | `SESSION_COOKIE_SECURE` n'est pas `false`                                           |
| « Pas d'accès à l'Espace Bureau »                   | L'adresse n'a pas de rôle : utiliser un compte fictif, ou demander l'accès          |
| Écran d'erreur, et l'API ne répond pas              | uvicorn n'est pas lancé, ou pas sur le port 8000                                    |

## Organisation du dépôt

| Dossier                | Contenu                                                                       |
| ---------------------- | ----------------------------------------------------------------------------- |
| `web/`                 | Écrans : React 18, TypeScript strict, Vite. Lit et écrit uniquement via l'API |
| `api/`                 | API Python : FastAPI. Un dossier par module, toutes les écritures métier      |
| `supabase/migrations/` | Migrations SQL des schémas `bureau` et `tresorerie`                           |
| `docs/`                | Architecture, conventions, modules, décisions, journal                        |
| `.github/`             | CI, modèle de PR                                                              |

## Environnements

Un seul projet Vercel, `espace-bureau`, en mode **Services**
([décision 0013](docs/decisions/0013-un-projet-vercel-services.md)) : le front (`web/`, Vite) et
l'API (`api/`, FastAPI) sont deux services du même déploiement, sur la même adresse. Le
[`vercel.json`](vercel.json) de la racine envoie `/api/...` à l'API, tout le reste au front (règles :
« [Adresses profondes](docs/environnement-dev.md#adresses-profondes-repli-spa) »).
`develop` est déployée en Preview sur le domaine de dev, `main` en Production. Pas de préprod
([décision 0009](docs/decisions/0009-pas-de-preprod.md)).

|                            | Dev                                        | Prod (plus tard)                     |
| -------------------------- | ------------------------------------------ | ------------------------------------ |
| Branche Git                | `develop`                                  | `main`                               |
| Environnement Vercel       | Preview, branche `develop`                 | Production                           |
| Front (`web/`)             | `https://dev.bureau.manssuetude.com`       | `https://bureau.manssuetude.com`     |
| API (`api/`)               | `https://dev.bureau.manssuetude.com/api`   | `https://bureau.manssuetude.com/api` |
| Base Supabase              | `manssuetude-dev` (`jntenxczjjdrvcbwpylh`) | `espace-membre` (production)         |
| Rôle de connexion          | `eb_api` (transaction pooler, port 6543)   | `eb_api`                             |
| `ENVIRONMENT`              | `development`                              | `production`                         |
| Connexion des utilisateurs | code mail `@manssuetude.com` (EB-006)      | Google, code mail en secours         |
| Région des fonctions       | `dub1` (Dublin), dans `vercel.json`        | `dub1`                               |
| Tâche planifiée            | à la main, `POST /api/v1/cron/run` (admin) | `GET /api/v1/cron/tick`, 6 h UTC     |

Mise en place de l'environnement (Vercel, DNS, variables, pannes) :
[`docs/environnement-dev.md`](docs/environnement-dev.md).

**Aujourd'hui, la dev répond sur <https://espace-bureau-dusky.vercel.app>.** Le domaine `dev.bureau.manssuetude.com`
n'est pas encore relié (EB-002) : dans la documentation, le remplacer par cette adresse.

Toutes les variables, leur rôle et leur caractère secret sont décrits dans
[`api/.env.example`](api/.env.example) et [`web/.env.example`](web/.env.example). Aucun secret
n'est dans le dépôt : ils vivent dans Vercel et dans Bitwarden. Les variables du projet sont
communes aux deux services : **jamais de secret sous un nom `VITE_*`**, car Vite copie ces
variables dans le code envoyé au navigateur.

L'API refuse de démarrer si `DATABASE_URL` se connecte avec `postgres`, ou si
`ENVIRONMENT=development` et que l'URL vise le projet de production
([décision 0012](docs/decisions/0012-role-eb-api.md)). `GET /api/health` (et `/api/v1/health`)
renvoie `{"status": "ok", "database": "ok"}` quand l'API lit `bureau` et `tresorerie`, sinon un
code 503 sans détail. Toutes les routes de l'API commencent par `/api` : Vercel transmet le
chemin complet à FastAPI, préfixe compris.

### Déployer la dev

**Aucun développeur n'a besoin d'un accès à Vercel** : le déploiement passe par le workflow
[`deploy-dev.yml`](.github/workflows/deploy-dev.yml) de GitHub, et il suffit d'avoir le droit d'écriture sur le dépôt
(EB-002). Fusionner dans `develop` ne déploie rien tout seul, car le compte Vercel est limité à 100 déploiements par jour,
tous projets compris.

| Quand                                                     | Comment                                                                               |
| --------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| Fin d'une série ([`CONTRIBUTING.md`](CONTRIBUTING.md) §3) | Mettre `[deploy]` dans le titre de la PR vers `develop` : sa fusion lance le workflow |
| À la main, si Wilfried le demande ou après un échec       | GitHub > **Actions** > « Déployer la dev » > **Run workflow**, branche `develop`      |
| La même chose au clavier                                  | `gh workflow run deploy-dev.yml --ref develop`, puis `gh run watch`                   |

Sur une fusion sans `[deploy]`, le workflow apparaît « Skipped » : c'est normal. Il déploie toujours le dernier commit de
`develop`.

**Vérifier, sans Vercel.** Un workflow vert veut dire que le déploiement est demandé, pas qu'il a réussi. Quelques minutes
plus tard, ouvrir la dev et constater le changement livré. `/api/health` seul ne suffit pas : l'ancienne version y répond
aussi. Si rien n'a changé après quinze minutes, prévenir Wilfried, qui lit le résultat dans Vercel > Deployments.

**Réglage, une seule fois, par Wilfried** : Vercel > `espace-bureau` > Settings > Git > **Deploy Hooks**, nom `dev`,
branche `develop`. Mettre l'adresse obtenue dans GitHub > Settings > Secrets and variables > Actions, secret
`VERCEL_DEPLOY_HOOK_DEV`, et dans Bitwarden, entrée « EB dev ». **C'est un secret** : qui l'a peut déployer. Jamais dans le
code, dans une PR ni dans une discussion. En cas de fuite, la supprimer dans Vercel et en créer une autre.

Dans Vercel, le bouton **Redeploy** reconstruit le commit de la ligne choisie, même ancien, et lui donne l'adresse de dev :
préférer le workflow.

## Mails

Tout mail part par un seul service, [`email_service.py`](api/app/modules/socle/email_service.py), avec un
seul modèle, [`email_template.py`](api/app/modules/socle/email_template.py) (EB-018). Pour en ajouter un,
voir le [guide d'API du socle](api/docs/SOCLE_API.md#12-mails-eb-018).

- **Hors production**, seuls les domaines d'`EMAIL_ALLOWED_DOMAINS` reçoivent des mails. Vide, ce sont
  `manssuetude.com` et `resend.dev`. En production, la variable n'est jamais lue.
- **Logo** : joint à chaque mail, tiré de `logo-M-1024.png` par `web/scripts/icones.py`. L'envoi groupé de
  Resend refuse les pièces jointes : chaque mail est un appel, cinq par seconde au plus.
- **Vérifier en dev** : « Outils de dev », « M'envoyer un mail », avec le compte `dev@manssuetude.com`
  (page visible avec `VITE_SHOW_DEV_PAGES`).

### Lancer les tâches planifiées à la main en dev (EB-019)

Les crons Vercel ne tournent qu'en Production. En dev, connecté avec un compte admin (par exemple
`dev@manssuetude.com`), ouvrir **Outils de dev** dans le menu (« Plus » sur téléphone) et cliquer
sur « Lancer les tâches du jour ». Le résultat de chaque tâche et la durée s'affichent. En ligne, il
faut `VITE_SHOW_DEV_PAGES` = `true` en Preview (section « Environnements »).

Un lancement manuel ne prend pas le verrou du jour et garde son auteur. Hors
`ENVIRONMENT=development`, la route répond `404`. Chaque passage est tracé dans
`bureau.scheduled_runs` et `bureau.scheduled_task_runs` (et donc dans `bureau.audit_log`). Si une
tâche échoue pendant un passage du cron, un mail court part à `ALERT_EMAIL`.

Détail : [décision 0016](docs/decisions/0016-taches-planifiees.md) et
[`api/docs/SOCLE_API.md`](api/docs/SOCLE_API.md#5-get-apiv1crontick).

### Créer le compte admin de dev

En dev : **dev@manssuetude.com**. L'adresse n'est écrite nulle part dans le code : elle se passe
en argument. À lancer par Wilfried, une fois la migration `202612282100_droits_bureau.sql`
appliquée sur la dev, depuis `api/` (environnement virtuel activé) :

```bash
ENVIRONMENT=development DATABASE_URL='<URL eb_api de la dev, Bitwarden>' \
  python -m app.cli.bootstrap_admin dev@manssuetude.com
```

La commande refuse de tourner hors `ENVIRONMENT=development`, sur la base de production ou avec
une adresse hors `@manssuetude.com`. Elle crée si besoin la fiche « Compte Dev » (active, membre),
la relie dans `bureau.google_accounts` et lui attribue le rôle admin, avec un motif écrit au
journal. Elle est rejouable sans doublon et affiche ce qu'elle a fait. Détail :
[`api/docs/SOCLE_API.md`](api/docs/SOCLE_API.md#compte-admin-de-dev).

### Remplir la base de dev d'un jeu de test

**Une seule commande** remet les données fictives : comptes de test aux droits différents, personnes, commission,
séances, sondages et questionnaires, communs à l'EB et à l'EM (EB-014, COM-006).

```bash
cd api && source .venv/bin/activate
python -m app.cli.seed_dev_data
```

Elle lit `ENVIRONMENT=development`, `DATABASE_URL` et `EM_DATABASE_URL` dans `api/.env` : demande les valeurs à
Wilfried. Elle refuse toute autre base que la dev, ajoute ce qui manque et replace les séances fictives « à venir » dans
le futur. Elle ne modifie rien d'autre et ne supprime rien : à relancer quand ces séances sont passées. La base est
commune à toute l'équipe : préviens avant. Contenu et limites :
[`api/docs/SOCLE_API.md`](api/docs/SOCLE_API.md#données-de-test-de-dev).

### Lancer les deux services en local comme sur Vercel

Facultatif : `npm run dev` et `uvicorn` suffisent au quotidien (voir « Démarrer en local »). Pour
tester le routage de `vercel.json`, avec la CLI Vercel (`npm i -g vercel`) et Python **3.12**
(Vercel lit `api/.python-version` ; `vercel dev` échoue avec un Python plus récent) :

```bash
cd api && python3.12 -m venv .venv && source .venv/bin/activate && pip install -r requirements-dev.txt
cd .. && vercel dev --local      # http://localhost:3000 et http://localhost:3000/api/health
```

`vercel dev --local` lit `api/.env` et `web/.env.local` ; laisser `VITE_API_BASE_URL` vide, les
appels restent sur la même adresse. Il ne demande ni compte ni lien au projet Vercel.

## App installable et notifications

L'EB s'installe comme une app et envoie des notifications aux appareils (EB-016,
[décision 0018](docs/decisions/0018-notifications-appareils.md)).

**Clé d'envoi**, une par environnement. Depuis `api/`, environnement virtuel activé :

```bash
python -m app.cli.generate_vapid_key
```

La commande affiche les deux clés dans le terminal et n'écrit aucun fichier. Ranger la clé privée dans
Bitwarden, puis dans Vercel sous `VAPID_PRIVATE_KEY`, avec `VAPID_SUBJECT`. Redéployer. La clé publique
n'est à saisir nulle part.

**Installer et tester en dev**, avec le compte `dev@manssuetude.com` :

1. Android (Chrome) : menu, « Ajouter à l'écran d'accueil » ou « Installer ». iPhone (iOS 16.4 au
   moins) : bouton Partager, « Sur l'écran d'accueil », puis ouvrir l'app depuis son icône et s'y
   connecter. Ordinateur (Chrome, Edge) : icône d'installation de la barre d'adresse.
2. Cloche, « Activer les notifications », accepter.
3. « Outils de dev », « M'envoyer une notification » (page visible avec `VITE_SHOW_DEV_PAGES`).

**En local**, le service worker n'existe que dans un build : `npm run build` puis `npm run preview`
dans `web/`, avec l'API lancée à côté.

**Icônes et logo des mails** : tous tirés de `web/public/logo-M-1024.png` par `python3 web/scripts/icones.py` (Pillow).

## Mails suspendus

**À rebrancher avant la mise en production.** L'offre gratuite de Resend s'arrête à 100 mails par jour,
codes de connexion compris. Tant que le garde-fou de quota n'existe pas (COM-014,
[décision 0010](docs/decisions/0010-resend-garde-fou.md)), l'EB n'envoie aucun mail de masse. Ces envois,
que l'ancien admin de l'EM faisait, sont donc suspendus. Le plan validé, avec l'ordre de rebranchement, est
dans [`docs/plan-com-014.md`](docs/plan-com-014.md). D'ici là, toute nouvelle fonction qui envoie des mails
(annonces, relances) se code avec l'envoi coupé et s'ajoute à cette liste :

| Quand                                | À qui                                                        | Tâche  |
| ------------------------------------ | ------------------------------------------------------------ | ------ |
| Ouverture d'un sondage               | Membres actifs                                               | EB-032 |
| Relance d'un sondage, avant sa fin   | Membres sans réponse, ou seulement les inscrits de sa séance | EB-032 |
| Rappel des avis après une séance     | Présents qui n'ont pas donné d'avis                          | EB-033 |
| Ouverture des propositions de thèmes | Membres actifs                                               | EB-031 |
| Fermeture des propositions de thèmes | Membres qui l'ont demandé (EM-053)                           | EB-031 |
| Lancement du vote des thèmes         | Membres actifs                                               | EB-031 |
| Publication d'un questionnaire       | Membres actifs                                               | EB-033 |
| Awards : annonce de l'édition        | Membres actifs                                               | EB-036 |
| Awards : ouverture des nominations   | Membres actifs                                               | EB-036 |
| Awards : ouverture du vote           | Membres actifs                                               | EB-036 |
| Awards : rappel avant la fin du vote | Membres qui n'ont pas voté partout                           | EB-036 |
| Awards : résultats publiés           | Membres actifs                                               | EB-036 |
| Rappel des invités en attente        | Intégration (qui modifie les invitations)                    | EB-039 |

La relance des sondages et le rappel des avis partaient d'un bouton de l'ancien admin de l'EM, retiré avec
EM-026 : plus aucune des deux apps ne les envoie.

Seule exception : l'annulation d'une séance prévient ses inscrits, dans la limite de 80 mails par jour
(EB-025). Pour les Awards, enregistrer le calendrier dans l'EB met `award_settings.email_mode` à `off`,
car le cron de l'EM envoie ces mails. Une fois COM-014 en place, rebrancher chaque ligne, puis la retirer d'ici.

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
(grants) et les triggers d'audit de 24 tables** (`users`, `commission_members`,
`session_attendances`, `guest_decisions`, `commissions`, `commission_permissions`, depuis EB-025 les
10 tables du domaine Séances, depuis EB-036 5 tables des Awards et `guest_limit_exceptions`, et depuis EB-112 `session_invites` et
`invitation_requests`, voir les
décisions [0011](docs/decisions/0011-audit-et-acces-em.md), [0020](docs/decisions/0020-domaine-seances.md) et
[0021](docs/decisions/0021-awards.md)). Elles ne créent ni ne modifient jamais
une table, une colonne ou une contrainte de `public` : si une migration EB en a besoin, l'évolution
se fait d'abord dans l'EM, par Alembic.

L'API EM lit 9 vues de l'EB avec son rôle `em_api`, créé par la migration Alembic `27ec4af28567` :
sans ce rôle, `202612291800_vues_em_api.sql` s'arrête avec un message clair. Ces 9 vues sont en
`security_invoker = false`, toutes les autres en `true`. Le **Security Advisor** de Supabase les
signale (« Security Definer View ») : c'est voulu, ne pas les « corriger »
([décision 0017](docs/decisions/0017-vues-em-api.md)).

Fichier : `supabase/migrations/AAAAMMJJHHMM_description.sql`, une seule transaction, testé en local
avec son script de `supabase/tests/` avant la PR. La CI (job `sql`) rejoue toutes les migrations, EM
puis EB, et tous les tests sur un Postgres 17 jetable ; pour faire pareil en local :
[`supabase/tests/README.md`](supabase/tests/README.md).

### Appliquer en dev

**Wilfried applique la migration sur la base de dev avant la fusion de sa PR**, depuis la branche de
celle-ci ([`CONTRIBUTING.md`](CONTRIBUTING.md) §4). L'auteur donne les commandes dans la PR et ne la fusionne
qu'une fois l'application confirmée. Personne d'autre n'applique de migration, et une IA jamais. La CLI Supabase vise la base **locale** par défaut :
`--remote` est obligatoire pour viser le projet lié.

Version de la CLI Supabase : **3.8.0** (`npx supabase@3.8.0`), utilisée dans toutes les commandes
ci-dessous et dans [`supabase/README.md`](supabase/README.md). Pour changer de version, tester la
procédure sur la dev puis mettre à jour ce numéro ici.

```bash
git fetch && git switch <branche de la PR> && git pull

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
select 'vue sans security_invoker', n.nspname || '.' || c.relname
from pg_class c join pg_namespace n on n.oid = c.relnamespace
where n.nspname in ('bureau', 'tresorerie') and c.relkind = 'v'
  and not coalesce(c.reloptions @> array['security_invoker=true'], false)
  and n.nspname || '.' || c.relname not in ('tresorerie.v_situation_membre', 'tresorerie.v_mois_dus',
    'tresorerie.v_historique_cotisations', 'bureau.v_public_bureau', 'bureau.v_parametres_em',
    'bureau.v_annulations_seances', 'bureau.v_vitrines_commissions', 'bureau.v_objectifs_commissions',
    'bureau.v_refus_invitations')
union all
select 'trigger audit absent', 'public.' || t
from unnest(array['users', 'commission_members', 'session_attendances', 'guest_decisions', 'commissions',
  'commission_permissions', 'sessions', 'locations', 'themes', 'theme_proposal_windows', 'polls',
  'poll_questions', 'poll_options', 'questionnaires', 'questionnaire_questions', 'questionnaire_options',
  'award_categories', 'award_candidates', 'award_settings', 'award_winners', 'user_award_wins',
  'guest_limit_exceptions', 'session_invites', 'invitation_requests']) t
where not exists (
  select 1 from pg_trigger g join pg_class c on c.oid = g.tgrelid
  where g.tgname = 'audit_row' and c.relnamespace = 'public'::regnamespace and c.relname = t
)
union all
select 'trigger audit interdit (anonymat)', c.relname
from pg_trigger g join pg_class c on c.oid = g.tgrelid join pg_proc p on p.oid = g.tgfoid
where p.proname = 'audit_row' and c.relnamespace = 'public'::regnamespace
  and c.relname in ('session_registrations', 'poll_votes', 'questionnaire_responses', 'questionnaire_answers',
    'award_votes', 'award_nominations')
union all
select 'compte objets', n.nspname || ' : ' || count(*) filter (where c.relkind = 'r') || ' tables, '
       || count(*) filter (where c.relkind = 'v') || ' vues'
from pg_class c join pg_namespace n on n.oid = c.relnamespace
where n.nspname in ('bureau', 'tresorerie') group by n.nspname;
```

Après EB-042 (nouveaux membres), les comptes attendus sont `bureau : 27 tables, 13 vues` et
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
(production), `develop` (dev, cible des PR de série), `serie/<nom-court>`, `feature/<ID>-court` et `fix/<ID>-court`
depuis `develop` ; commits `type(ID): message`, sans `Co-Authored-By`.

## Documentation

Point d'entrée pour toute IA de code et tout nouveau développeur : [`CLAUDE.md`](CLAUDE.md).
