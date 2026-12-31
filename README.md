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

cd web && npm install && cp .env.example .env.local   # rien à remplir
npm run dev                                   # http://localhost:5173

cd ../api && python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt && cp .env.example .env   # DATABASE_URL : eb_api, base de dev (Bitwarden)
                                              # ENVIRONMENT=development, SESSION_COOKIE_SECURE=false
                                              # AUTH_SECRET : valeur propre au poste (voir .env.example)
uvicorn app.main:app --reload                 # http://localhost:8000/api/docs
```

En local, Vite relaie `/api` vers uvicorn : front et API sont sur la même adresse, comme sur
Vercel, et `VITE_API_BASE_URL` et `CORS_ORIGINS` restent vides. Pour se connecter, ouvrir
`http://localhost:5173/connexion` avec une adresse qui a accès à l'EB : sans clé Resend, le mail
qui contient le code s'affiche dans la console d'uvicorn (`[mail] Ton code de connexion…`).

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
« [Adresses profondes](#adresses-profondes-repli-spa) »).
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

### Mettre en place la dev (une fois, par Wilfried)

À faire **dans cet ordre**. Les étapes 1 et 2 sont à sauter si elles ont déjà été faites pour la
PR #3 (`202612281200_role_eb_api.sql` présente dans `migration list --remote` et mot de passe
d'`eb_api` dans Bitwarden).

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
`uvicorn app.main:app --reload` puis `curl http://127.0.0.1:8000/api/health`.

**3. Créer le projet Vercel `espace-bureau`**, dans l'équipe Vercel de Manssuétude (celle des
projets EM) :

1. Add New > Project > importer `Manssuetude/Espace-Bureau`. Nom : `espace-bureau`.
2. **Root Directory** : laisser la racine du dépôt (`./`), pas `web` ni `api`.
3. **Framework Preset** : **Services**, à choisir dans la liste si Vercel ne le détecte pas
   tout seul à partir de la clé `services` du `vercel.json` de la racine. Ne rien saisir dans les commandes de build : chaque service a les
   siennes (Vite pour `web`, FastAPI pour `api`).
4. Avant le premier déploiement, ouvrir Environment Variables et saisir les variables du tableau
   ci-dessous. Pour chacune : environnement **Preview** seulement, champ **branche** = `develop`.
   Si le projet est déjà créé : Settings > Environment Variables.

   | Variable                | Valeur                                                                          | Sensitive |
   | ----------------------- | ------------------------------------------------------------------------------- | --------- |
   | `ENVIRONMENT`           | `development`                                                                   | non       |
   | `DATABASE_URL`          | l'URL rangée dans Bitwarden (étape 2)                                           | **oui**   |
   | `EM_BASE_URL`           | `https://espace-membre-dev.vercel.app` (liens des mails aux membres)            | non       |
   | `TIMEZONE`              | `Europe/Paris`                                                                  | non       |
   | `CRON_SECRET`           | générée comme à l'étape 2, rangée dans Bitwarden                                | **oui**   |
   | `WEBSITE_API_SECRET`    | générée comme à l'étape 2, la même que `WORKSPACE_API_SECRET` du site           | **oui**   |
   | `AUTH_SECRET`           | générée comme à l'étape 2, **propre à la dev**                                  | **oui**   |
   | `RESEND_API_KEY`        | clé du compte Resend de dev (Bitwarden)                                         | **oui**   |
   | `RESEND_FROM_EMAIL`     | adresse d'envoi vérifiée dans le compte Resend de dev                           | non       |
   | `EMAIL_ALLOWED_DOMAINS` | `manssuetude.com,resend.dev` : seuls domaines qui reçoivent des mails en dev    | non       |
   | `GOOGLE_ALLOWED_DOMAIN` | `manssuetude.com`                                                               | non       |
   | `ALERT_EMAIL`           | `dev@manssuetude.com`                                                           | non       |
   | `VAPID_PRIVATE_KEY`     | affichée par la commande de la section « App installable », **propre à la dev** | **oui**   |
   | `VAPID_SUBJECT`         | `mailto:dev@manssuetude.com`                                                    | non       |

   Facultative : `VITE_SHOW_DEV_PAGES` = `true` affiche la démonstration des composants communs
   (`/dev/composants`) et, pour l'admin, les outils de dev (`/dev/outils`). **Preview seulement.**
   Lue au build : redéployer après l'avoir ajoutée. Un build de Production l'ignore
   (`web/vite.config.ts`). En local, `npm run dev` affiche ces pages sans réglage.

   `AUTH_SECRET` est **différent pour chaque environnement** (poste local, dev, prod) : ne jamais
   recopier celui de la dev ailleurs. Les variables de **prod** ne sont saisies que **le jour de
   la mise en production**, environnement Production : rien avant.

   Ne pas saisir :
   - `CORS_ORIGINS`, `VITE_API_BASE_URL` et `SESSION_COOKIE_SECURE` : ne servent qu'en local ;
   - `STRIPE_*` (pas encore utilisées), `GOOGLE_CLIENT_ID` et `GOOGLE_SERVICE_ACCOUNT_JSON` (pas de
     connexion Google en dev).

5. Settings > Git > **Production Branch** : `main`. Un push sur `develop` ne déploie rien : la dev se
   déploie avec le Deploy Hook ([Déployer la dev](#déployer-la-dev)).
6. Settings > **Deployment Protection** > Vercel Authentication : **désactivé**. Sinon l'adresse
   de dev demande une connexion Vercel, et `/api/health` ne répond pas.
7. Settings > **Domains** > Add : `dev.bureau.manssuetude.com`. Environnement : **Preview**,
   branche `develop`. Noter l'enregistrement DNS que Vercel affiche.

**4. Ajouter l'enregistrement DNS**, chez l'hébergeur DNS de `manssuetude.com`. Un seul :

| Type    | Nom          | Valeur                                      |
| ------- | ------------ | ------------------------------------------- |
| `CNAME` | `dev.bureau` | la valeur affichée par Vercel à l'étape 3.7 |

Vercel affiche une cible propre au projet (par exemple `cname.vercel-dns.com` ou
`xxxx.vercel-dns-0xx.com`) : recopier exactement la sienne. Attendre que le domaine passe à
« Valid Configuration » dans Vercel : le certificat HTTPS est créé tout seul.

**5. Déployer `develop`** : si les variables ont été saisies après le premier déploiement de
`develop`, redéployer avec le Deploy Hook (voir ci-dessous).

#### Déployer la dev

Un push ou une fusion sur `develop` ne déploie pas : le compte Vercel est limité à 100 déploiements
par jour, tous projets compris. La dev se déploie **à la fin d'une série**
([`CONTRIBUTING.md`](CONTRIBUTING.md) §3), ou quand Wilfried le demande, avec un Deploy Hook.

**Déployer la dev** : mettre `[deploy]` dans le titre de la PR fusionnée dans `develop`, ou lancer
`gh workflow run deploy-dev.yml --ref develop`. Seule la PR de fin de série porte `[deploy]`. Suivre avec
`gh run watch`. Sans `[deploy]`, le workflow apparaît « Skipped » : c'est normal.

Le workflow [`deploy-dev.yml`](.github/workflows/deploy-dev.yml) ne fait que demander le déploiement : vert,
il ne prouve pas que le build a réussi. Vérifier dans Vercel > Deployments que le nouveau déploiement est
« Ready » sur le dernier commit de `develop`, puis que `/api/health` répond.

**Réglage, une seule fois** : Vercel > `espace-bureau` > Settings > Git > **Deploy Hooks**, nom `dev`, branche
`develop`. Mettre l'adresse obtenue dans GitHub > Settings > Secrets and variables > Actions, secret
`VERCEL_DEPLOY_HOOK_DEV`, et dans Bitwarden, entrée « EB dev ». **C'est un secret** : qui l'a peut déployer.
Jamais dans le code, dans une PR ni dans une discussion. En cas de fuite, la supprimer dans Vercel et en
créer une autre.

Le hook construit toujours le dernier commit de `develop`. Le bouton **Redeploy** reconstruit le commit
de la ligne choisie, même ancien, et lui donne l'adresse de dev : ne l'utiliser que sur la ligne la plus
récente, et seulement s'il n'y a rien de nouveau sur `develop`.

**6. Vérifier** :

```bash
curl -s https://dev.bureau.manssuetude.com/api/health
# attendu : {"status":"ok","database":"ok"}
```

Puis ouvrir `https://dev.bureau.manssuetude.com` : la page d'accueil s'affiche et indique que
l'API répond.

**7. Vérifier les trois points que la documentation de Vercel ne garantit pas.** Services est en
bêta : ces trois points n'ont pu être testés qu'en local. À contrôler après le premier
déploiement de `develop`. Si l'un échoue, appliquer le contournement indiqué ; la correction
définitive du dépôt passe par une PR.

| Point                        | Comment le vérifier                                                                                                                                                                                                                                                                                                                                                                            | S'il échoue                                                                                                                                                                                                                 |
| ---------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Framework Services           | Settings > Build and Deployment > Framework Preset affiche « Services ». Dans le journal du build du déploiement, les deux services `web` et `api` sont construits.                                                                                                                                                                                                                            | Choisir « Services » dans Framework Preset, Root Directory à la racine, puis Redeploy. Si « Services » n'est pas proposé ou que le build échoue encore : repli sur deux projets (décision 0013).                            |
| Région `dub1`                | `curl -sI https://dev.bureau.manssuetude.com/api/health \| grep -i x-vercel-id` : la valeur contient `::dub1::` (la première région est celle du réseau, la seconde celle de la fonction). Ou : déploiement > Resources > fonction de l'API, région Dublin.                                                                                                                                    | Settings > Functions > Function Region : Dublin (`dub1`), puis Redeploy. Le réglage du projet remplace alors celui du `vercel.json`, qui sera corrigé par une PR (par exemple `regions` dans `functions` du service `api`). |
| Repli SPA du front construit | Ouvrir `https://dev.bureau.manssuetude.com/une/adresse/inconnue` : la page de l'application s'affiche, pas une page 404 de Vercel. Vérifier aussi qu'un fichier réel reste servi avec son type : un fichier de `/assets/` (adresse lue dans le code source de la page) ou de `web/public` ne renvoie pas du HTML, et un fichier absent (`curl -sI …/absent.png`) répond 404, pas `index.html`. | Voir « [Adresses profondes](#adresses-profondes-repli-spa) ».                                                                                                                                                               |

**En cas d'échec de `/api/health`**, lire les logs dans Vercel (projet `espace-bureau` > Logs,
filtre sur le service `api`) :

- `ModuleNotFoundError` au démarrage (`No module named 'fastapi'`) : d'abord vérifier **quel
  commit** est déployé. Le 29/12, l'erreur venait de redéploiements d'un vieux déploiement de la
  PR #4, d'avant la correction des dépendances (PR #5), qui avaient pris l'adresse
  `espace-bureau-dusky.vercel.app`. Déployer le dernier commit de `develop` avec le Deploy Hook (voir
  « [Déployer la dev](#déployer-la-dev) »). Si le commit est bien le dernier : vérifier `[project] dependencies`
  de `api/pyproject.toml`, que Vercel lit avant `requirements.txt`.
- `Démarrage refusé : … production` : `DATABASE_URL` vise le projet de production. La corriger.
- `Démarrage refusé : … postgres` : l'URL utilise `postgres` au lieu d'`eb_api`.
- `santé : base injoignable (OperationalError)` : mot de passe, hôte ou port faux, ou mot de passe
  d'`eb_api` pas encore posé. Vérifier le port 6543 et l'utilisateur
  `eb_api.jntenxczjjdrvcbwpylh`.
- Code 401 ou page de connexion Vercel : la protection des déploiements est encore active (étape
  3.6).
- Page HTML au lieu du JSON : la réécriture `/api/(.*)` n'est pas appliquée. Vérifier que le
  projet est bien en Framework Services (étape 7).

**Seule `main` se déploie à chaque push** : `git.deploymentEnabled` dans `vercel.json`. `develop` se
déploie avec le Deploy Hook ([Déployer la dev](#déployer-la-dev)). Les autres branches et les PR ne
créent aucun déploiement, donc aucune adresse Preview. L'ancien réglage du tableau de bord (Settings > Git > **Ignored Build Step**)
n'est plus nécessaire. Ne pas utiliser `ignoreCommand` : avec `services`, Vercel le refuse à la racine,
et posé dans chaque service (PR #9) il ne bloquait pas les branches de travail.

### Adresses profondes (repli SPA)

Une adresse comme `/connexion` n'est pas un fichier : Vercel doit servir `index.html`, puis React
Router affiche l'écran. En mode Services, deux étages de règles dans [`vercel.json`](vercel.json) :

1. **La racine choisit le service** : `/api/(.*)` vers `api`, en premier, puis `/(.*)` vers `web`.
   Le choix est définitif : si le service répond 404, Vercel n'essaie pas la règle suivante.
2. **Le service `web` applique son repli** (`services.web.rewrites`) : les fichiers réels d'abord,
   puis toute adresse dont le dernier segment n'a pas d'extension sert `/index.html`. Un fichier
   absent (`.js`, `.png`) reste un vrai 404, jamais du HTML.

Ne pas remettre le repli à la racine avec `"path": "/index.html"` : en ligne, les adresses profondes
répondaient 404 (constaté le 30/12/2026). Un `web/vercel.json` n'est pas nécessaire. Le test
`web/tests/vercelRouting.test.ts` vérifie les règles, mais seul un vrai déploiement prouve qu'elles
marchent. Une branche n'a pas de Preview : vérifier sur la dev, après son déploiement :

```bash
B=https://espace-bureau-dusky.vercel.app
for p in /connexion /dev/composants /api/v1/health /assets/inexistant.js; do
  curl -s -o /dev/null -w "%{http_code} %{content_type} $p\n" "$B$p"
done
```

Attendu : `200 text/html` pour les deux premières, `200 application/json` pour l'API, `404` sans
HTML pour le fichier absent.

### Activer la connexion par code en dev (EB-006)

Le projet Vercel existe déjà : à faire une fois, **dans cet ordre**, après la fusion de la PR
EB-006 dans `develop`.

1. Appliquer la migration (CLI figée, voir « Migrations ») :

   ```bash
   git switch develop && git pull
   npx supabase@3.8.0 db push --remote --dry-run   # une seule attendue : 202612282200_connexion_code.sql
   npx supabase@3.8.0 db push --remote
   ```

   Facultatif : coller [`supabase/tests/202612282200_connexion_code_test.sql`](supabase/tests/202612282200_connexion_code_test.sql)
   dans l'éditeur SQL de la dev ; chaque contrôle affiche `OK` et rien ne reste.

2. Vercel > `espace-bureau` > Settings > Environment Variables : ajouter `AUTH_SECRET`,
   `RESEND_API_KEY`, `RESEND_FROM_EMAIL` et `GOOGLE_ALLOWED_DOMAIN` comme dans le tableau de
   l'étape 3.4 (Preview, branche `develop`). Ranger `AUTH_SECRET` et la clé Resend dans Bitwarden,
   entrée « EB dev ».
3. [Déployer la dev](#déployer-la-dev), pour que les variables soient lues.
4. Vérifier : ouvrir `https://dev.bureau.manssuetude.com`, qui renvoie vers `/connexion`. Saisir
   **dev@manssuetude.com** (compte admin de dev, ci-dessous), puis le code reçu dans cette boîte.
   La page d'accueil affiche « Connecté avec dev@manssuetude.com ». Une adresse hors domaine
   affiche « Utilise ton adresse Manssuétude ».

En cas d'échec : `503 envoi_indisponible`, clé ou adresse Resend absente ; `503
connexion_indisponible`, `AUTH_SECRET` absent ; aucun mail reçu, lire les logs du service `api`
(« Envoi du code de connexion refusé par Resend (statut …) » : adresse d'envoi non vérifiée dans
Resend). Ni l'adresse complète ni le code n'apparaissent dans les logs.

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

Pour appliquer la migration, après la fusion :

```bash
npx supabase@3.8.0 db push --remote --dry-run   # une seule attendue : 202612291000_taches_planifiees.sql
npx supabase@3.8.0 db push --remote
```

Puis ajouter `ALERT_EMAIL=dev@manssuetude.com` (Preview, branche `develop`) et redéployer
`develop`. Détail : [décision 0016](docs/decisions/0016-taches-planifiees.md) et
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

### Créer les comptes de test de dev

Trois comptes fictifs aux droits différents, `dev+tresorerie@manssuetude.com`,
`dev+integration@manssuetude.com` et `dev+secretariat@manssuetude.com`, avec les mêmes garde-fous :
`python -m app.cli.seed_test_accounts`. Commande complète et détail :
[`api/docs/SOCLE_API.md`](api/docs/SOCLE_API.md#comptes-de-test-de-dev).

### Remplir la base de dev d'un jeu de test

Personnes, commission, séances, sondages et questionnaires fictifs, communs à l'EB et à l'EM (COM-006) :
`python -m app.cli.seed_dev_data`. Lancée à la main par Wilfried, sur la base de dev seulement. Commande
complète et contenu : [`api/docs/SOCLE_API.md`](api/docs/SOCLE_API.md#jeu-de-données-de-test-de-dev).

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

Point d'entrée pour toute IA de code et tout nouveau développeur : [`AGENTS.md`](AGENTS.md).
