# Environnement de dev : mise en place

> Fait une fois par Wilfried, gardé pour refaire un environnement ou comprendre une panne. Un développeur n'en a pas
> besoin : il s'installe avec le [README](../README.md#démarrer-en-local) et déploie avec
> [« Déployer la dev »](../README.md#déployer-la-dev).

## Mettre en place la dev (une fois, par Wilfried)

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

Facultatif : coller [`supabase/tests/202612281200_role_eb_api_test.sql`](../supabase/tests/202612281200_role_eb_api_test.sql)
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
   déploie avec le Deploy Hook ([Déployer la dev](../README.md#déployer-la-dev)).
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
`develop`, redéployer avec le Deploy Hook ([Déployer la dev](../README.md#déployer-la-dev)).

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
  « [Déployer la dev](../README.md#déployer-la-dev) »). Si le commit est bien le dernier : vérifier `[project] dependencies`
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
déploie avec le Deploy Hook ([Déployer la dev](../README.md#déployer-la-dev)). Les autres branches et les PR ne
créent aucun déploiement, donc aucune adresse Preview. L'ancien réglage du tableau de bord (Settings > Git > **Ignored Build Step**)
n'est plus nécessaire. Ne pas utiliser `ignoreCommand` : avec `services`, Vercel le refuse à la racine,
et posé dans chaque service (PR #9) il ne bloquait pas les branches de travail.

## Adresses profondes (repli SPA)

Une adresse comme `/connexion` n'est pas un fichier : Vercel doit servir `index.html`, puis React
Router affiche l'écran. En mode Services, deux étages de règles dans [`vercel.json`](../vercel.json) :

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

## Activer la connexion par code en dev (EB-006)

Le projet Vercel existe déjà : à faire une fois, **dans cet ordre**, après la fusion de la PR
EB-006 dans `develop`.

1. Appliquer la migration (CLI figée, voir « Migrations ») :

   ```bash
   git switch develop && git pull
   npx supabase@3.8.0 db push --remote --dry-run   # une seule attendue : 202612282200_connexion_code.sql
   npx supabase@3.8.0 db push --remote
   ```

   Facultatif : coller [`supabase/tests/202612282200_connexion_code_test.sql`](../supabase/tests/202612282200_connexion_code_test.sql)
   dans l'éditeur SQL de la dev ; chaque contrôle affiche `OK` et rien ne reste.

2. Vercel > `espace-bureau` > Settings > Environment Variables : ajouter `AUTH_SECRET`,
   `RESEND_API_KEY`, `RESEND_FROM_EMAIL` et `GOOGLE_ALLOWED_DOMAIN` comme dans le tableau de
   l'étape 3.4 (Preview, branche `develop`). Ranger `AUTH_SECRET` et la clé Resend dans Bitwarden,
   entrée « EB dev ».
3. [Déployer la dev](../README.md#déployer-la-dev), pour que les variables soient lues.
4. Vérifier : ouvrir `https://dev.bureau.manssuetude.com`, qui renvoie vers `/connexion`. Saisir
   **dev@manssuetude.com** (compte admin de dev, ci-dessous), puis le code reçu dans cette boîte.
   La page d'accueil affiche « Connecté avec dev@manssuetude.com ». Une adresse hors domaine
   affiche « Utilise ton adresse Manssuétude ».

En cas d'échec : `503 envoi_indisponible`, clé ou adresse Resend absente ; `503
connexion_indisponible`, `AUTH_SECRET` absent ; aucun mail reçu, lire les logs du service `api`
(« Envoi du code de connexion refusé par Resend (statut …) » : adresse d'envoi non vérifiée dans
Resend). Ni l'adresse complète ni le code n'apparaissent dans les logs.
