# 0013 · Un seul projet Vercel en Services

- **Statut :** acceptée ; remplace les deux projets Vercel (front et API) d'EB-002 (PR #3)
- **Date :** 2026-12-28
- **Décideurs :** Wilfried
- **Mise à jour du 31/12/2026 :** la dev garde l'adresse `espace-bureau-dusky.vercel.app`. Le domaine
  `dev.bureau.manssuetude.com`, prévu au départ et cité dans le contexte, n'est pas créé (EB-002).

## Contexte

EB-002 (PR #3) prévoyait le modèle de l'Espace Membre : deux projets Vercel, `espace-bureau-web`
(`dev.bureau.manssuetude.com`) et `espace-bureau-api` (`api-dev.bureau.manssuetude.com`). Cela
fait deux projets à régler, deux domaines et deux enregistrements DNS par environnement, des
variables en double, et du CORS entre le front et l'API.

Vercel propose le mode **Services** : plusieurs services (ici un front Vite et une API FastAPI)
dans un seul projet et un seul déploiement, routés par le `vercel.json` de la racine. Rien n'avait
encore été créé dans Vercel ni dans le DNS.

## Décision

Un seul projet Vercel, `espace-bureau`, en mode Services, décrit par le
[`vercel.json`](../../vercel.json) de la racine :

- service `web` (dossier `web/`, Vite), qui reçoit tout ce qui ne commence pas par `/api` ;
- service `api` (dossier `api/`, FastAPI, `app.main:app`, 60 s au plus par requête), qui reçoit
  `/api/...` ;
- région `dub1`, et la tâche planifiée `GET /api/v1/cron/tick` (production seulement).

Vercel transmet à FastAPI le chemin complet, **préfixe `/api` compris** : toutes les routes de
l'API commencent par `/api` (`/api/health`, `/api/v1/...`, `/api/docs` hors production). Le front
appelle l'API en relatif, sur la même adresse : `VITE_API_BASE_URL` et `CORS_ORIGINS` ne servent
plus qu'en local. La version de Python est figée à 3.12 (`api/.python-version` et
`requires-python` de `api/pyproject.toml`).

```mermaid
flowchart LR
  N[Navigateur] --> D[espace-bureau-dusky.vercel.app]
  D -->|/api/...| A[service api : FastAPI]
  D -->|tout le reste| W[service web : Vite, fichiers construits]
  A -->|eb_api, pooler 6543| DB[(Supabase manssuetude-dev)]
```

À retenir : une seule adresse par environnement ; l'aiguillage se fait sur le préfixe `/api`, que
FastAPI reçoit tel quel. Le front ne connaît pas l'adresse de l'API.

## Mode bêta et repli

Services est **en bêta** chez Vercel. Trois points ne sont pas garantis par sa documentation et
n'ont été vérifiés qu'en local avec `vercel dev` : la région `dub1` posée à la racine, le repli
vers `index.html` pour les adresses profondes du front construit, et le choix de « Services »
comme Framework Preset dans le tableau de bord. La
[mise en place de la dev](../environnement-dev.md) dit comment les vérifier
après le premier déploiement.

**Mise à jour du 30/12/2026** : le repli vers `index.html` posé à la racine échouait en ligne (404).
Il est maintenant dans les règles du service `web`
([« Adresses profondes »](../environnement-dev.md#adresses-profondes-repli-spa)).

**On refait le point avant la mise en production.** Si Services pose problème (bêta retirée,
comportement qui change, limite gênante), le repli est de **revenir à deux projets Vercel**, `web`
et `api`, **sans changer le code** : les routes de l'API gardent leur préfixe `/api`, et le front
sait déjà appeler une autre adresse. Il faudrait alors :

- **`vercel.json`** : supprimer celui de la racine et recréer `web/vercel.json` (région `dub1`,
  réécriture `/(.*)` vers `/index.html`) et `api/vercel.json` (région `dub1`, `maxDuration` 60,
  cron `/api/v1/cron/tick`) ; Root Directory `web` et `api` dans les deux projets ;
- **`VITE_API_BASE_URL`** : dans le projet `web`, l'origine de l'API (par exemple
  `https://api-dev.bureau.manssuetude.com`, sans `/api`), puis redéployer, car elle est lue au
  build ;
- **`CORS_ORIGINS`** : dans le projet `api`, l'origine du front (par exemple
  `https://espace-bureau-dusky.vercel.app`) ;
- un deuxième domaine et un deuxième `CNAME` par environnement, et les variables de l'API
  déplacées dans le projet `api`.

## Ignored Build Step et redéploiements

Ne construire que `develop` et `main` se règle dans le tableau de bord (Settings > Git > Ignored
Build Step), pas avec `ignoreCommand` dans `vercel.json`. Avec `services`, Vercel refuse
`ignoreCommand` à la racine (« the owning service is ambiguous »). Posé dans chaque service
(PR #9), il était accepté par `vercel build` mais **ne bloquait pas** les branches de travail : il
a été retiré (PR #10).

Correction du 29/12 : la PR #10 attribuait à cet `ignoreCommand` l'erreur `No module named
'fastapi'` de l'API de dev. C'était faux. L'erreur venait de **redéploiements d'un vieux
déploiement** de la PR #4, d'avant la correction des dépendances (PR #5), qui avaient pris
l'adresse `espace-bureau-dusky.vercel.app`. Règle : pour mettre à jour la dev, toujours redéployer
le déploiement le plus récent de `develop`, jamais un « Redeploy of » ancien ni le bouton d'une
notification. La procédure est dans le
[README, section « Environnements »](../../README.md#environnements).

## Options écartées

- Deux projets Vercel (modèle de l'EM) : deux fois plus de réglages, deux domaines et du CORS,
  pour une petite équipe bénévole. C'est le repli si Services ne tient pas.
- Retirer le préfixe `/api` avant FastAPI (routes à la racine de l'API) : Vercel ne le fait pas,
  et le repli sur deux projets demanderait alors de changer toutes les routes.
- Réécriture du front vers une API externe (`/api/:path*` vers un autre projet) : garde deux
  projets à régler, sans le bénéfice d'un seul déploiement.

## Conséquences

- Un seul domaine et un seul `CNAME` par environnement ; front et API toujours déployés ensemble,
  dans la même version.
- Plus de CORS sur Vercel : l'API n'ajoute ses en-têtes que si `CORS_ORIGINS` est défini, en
  local.
- Les variables du projet sont communes aux deux services : jamais de secret sous un nom `VITE_*`,
  puisque Vite copie ces variables dans le code envoyé au navigateur.
- La protection des déploiements vaut pour tout le projet : désactivée, elle rend publiques les
  adresses de Preview du front et de l'API. La dev ne contient que des données de test.
- Le cron Vercel appelle en `GET` : `/api/v1/cron/tick` accepte `GET` (cron) et `POST` (appel à la
  main), avec `Authorization: Bearer <CRON_SECRET>`.
- L'EM garde ses deux projets : les deux applications ne sont plus déployées de la même façon.
