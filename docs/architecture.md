# Architecture de l'Espace Bureau

> Les schémas sont écrits en **Mermaid** : GitHub et VS Code (extension _Markdown Preview Mermaid
> Support_) les affichent comme des diagrammes. Ce qui est en pointillés n'existe pas encore.

L'Espace Bureau (EB) est l'une des deux applications du **Manssuétude Workspace**, avec l'Espace
Membre (EM). Les deux sont développées en parallèle et mises en production le même jour, sur une
seule base Supabase.

---

## 1. Deux applications, une base

```mermaid
flowchart TB
    subgraph EM["Espace Membre (EM)"]
        EMWeb["web EM<br/>React + Vite"]
        EMApi["API EM<br/>FastAPI, migrations Alembic"]
    end

    subgraph EB["Espace Bureau (EB) · ce dépôt"]
        EBWeb["web/<br/>React + Vite"]
        EBApi["api/<br/>FastAPI"]
    end

    subgraph DB["Supabase manssuetude-dev (dev) / espace-membre (prod)"]
        PUB[("schéma public<br/>Espace Membre, Alembic")]
        BUR[("schéma bureau<br/>EB, Supabase CLI")]
        TRE[("schéma tresorerie<br/>EB, Supabase CLI")]
    end

    EMWeb -- lit, écrit --> EMApi --> PUB
    EBWeb -- lit, écrit --> EBApi
    EBApi -- rôle eb_api --> BUR & TRE
    EBApi -- rôle eb_api, droits du tableau qui écrit quoi --> PUB
```

**À retenir :** chaque action est codée dans une seule des deux applications, celle qui correspond
à qui l'exécute (le membre dans l'EM, le Bureau dans l'EB). Le schéma `public` appartient à l'EM et
n'est **jamais modifié** par l'EB : il y lit et écrit des lignes selon le tableau « qui écrit
quoi », avec le rôle `eb_api` ([décision 0012](decisions/0012-role-eb-api.md)), et n'y pose que
des droits et les triggers d'audit. Les schémas `bureau` et `tresorerie` appartiennent à l'EB.

---

## 2. Le frontend ne connaît que l'API

```mermaid
flowchart LR
    N[Navigateur] --> W["web/<br/>aucune clé Supabase"]
    W -- axios + jeton Google --> A["api/<br/>FastAPI"]
    A -- clés secrètes --> EXT["Stripe, Resend,<br/>compte de service Google"]
    A --> DB[("bureau, tresorerie")]
    A -. lit .-> PUB[("public")]
```

**À retenir :** le web lit et écrit uniquement par l'API (voir
[décision 0008](decisions/0008-frontend-passe-par-api.md)). La RLS reste active en base comme
seconde protection, pas comme première porte d'accès depuis le navigateur.

---

## 3. Le chemin d'une écriture

Le même chemin pour tous les modules, du socle à la trésorerie.

```mermaid
sequenceDiagram
    participant N as Navigateur
    participant W as web (apiClient)
    participant R as Route (modules/<module>/routes.py)
    participant D as Dépendances (core/security.py)
    participant Sc as Schéma Pydantic
    participant Sv as Service (modules/<module>/services.py)
    participant Re as Repository (modules/<module>/repositories.py)
    participant DB as Base
    N->>W: action de l'écran
    W->>R: appel HTTP + jeton Google
    R->>D: jeton valide ? habilitation active ? droit suffisant sur le module ?
    alt droit refusé
        D-->>R: 403 droit_insuffisant
        R-->>W: erreur
        W-->>N: message clair, rien n'est écrit
    else droit accordé
        R->>Sc: validation du corps de la requête
        Sc->>Sv: appel du service
        Sv->>Re: lecture, écriture (même transaction)
        Re->>DB: SQL
        DB-->>Sv: résultat
        Sv-->>R: objet métier
        R-->>W: 200 / 201
        W-->>N: écran à jour
    end
```

**À retenir :** la route ne fait que vérifier les droits, valider et appeler un service ; tout le
SQL vit dans les repositories. Un service d'un module peut appeler le repository d'un autre module,
dans la même transaction : les modules s'appellent directement entre eux, jamais par HTTP interne.

---

## 4. Connexion

```mermaid
flowchart TD
    L["Se connecter"] --> G["Google OAuth"]
    G --> DOM{"Compte @manssuetude.com ?<br/>(vérifié côté API)"}
    DOM -- non --> X1["Refus"]
    DOM -- oui --> FM{"Compte relié à une<br/>fiche membre (public) ?"}
    FM -- non --> X2["Refus"]
    FM -- oui --> H{"Habilitation active ?"}
    H -- non --> X3["Refus : demander l'accès à l'administrateur"]
    H -- oui --> MOD["Pour chaque module : droit (aucun, lecture, modification)"]
```

**À retenir :** pas de jeton Supabase. L'API vérifie elle-même le jeton d'identité Google, le
domaine et l'habilitation ; aucune de ces vérifications ne vit dans l'écran. La connexion n'est pas
encore codée : `app/core/security.py` documente la dépendance à venir
(`get_current_user`, `require_right`).

---

## 5. Environnements

```mermaid
flowchart LR
    DEV["dev<br/>branche develop, Preview Vercel<br/>dev.bureau.manssuetude.com<br/>Supabase manssuetude-dev"] -- livraison develop vers main --> PROD["prod<br/>branche main, Production Vercel<br/>bureau.manssuetude.com<br/>Supabase espace-membre"]
    DEV -. copie jetable avant mise en prod .-> TMP["base jetable<br/>créée puis supprimée"]
```

**À retenir :** seulement deux environnements, pas de préprod (voir
[décision 0009](decisions/0009-pas-de-preprod.md)). La base de dev est partagée avec l'Espace
Membre : une migration y est appliquée par son auteur après la fusion dans `develop`. Les crons
Vercel ne sont actifs qu'en prod ; `/api/v1/cron/tick` exige toujours `CRON_SECRET`, et en dev
les tâches se lancent à la main ([décision 0016](decisions/0016-taches-planifiees.md)).
Un seul projet Vercel, `espace-bureau`, en mode Services : le front et l'API partagent la même
adresse, l'API sous `/api` ([décision 0013](decisions/0013-un-projet-vercel-services.md)).
Adresses, variables et procédure Vercel : [README, section « Environnements »](../README.md#environnements).

---

## 6. Services externes

| Service                  | Usage                                                        | Où vit la clé |
| ------------------------ | ------------------------------------------------------------ | ------------- |
| Google OAuth             | Connexion, domaine `@manssuetude.com`                        | `api/`        |
| Compte de service Google | Groupes, agenda, Drive, Docs                                 | `api/`        |
| Stripe                   | Paiements (mode test en dev)                                 | `api/`        |
| Resend                   | Mails, offre gratuite (100/jour), garde-fou de quota à venir | `api/`        |
| Cloudflare               | DNS, protection                                              | hors dépôt    |

Détails : [`securite-donnees.md`](securite-donnees.md).

---

## 7. Carte des dossiers

```
Espace-Bureau/
├── web/                        # écrans (React + Vite)
│   ├── src/app/                    routeur, mise en page, pages
│   ├── src/modules/<module>/       un dossier par module (composants, hooks, types)
│   ├── src/components/             composants communs, sans accès à l'API ni à Supabase
│   ├── src/components/common/      composants communs avec l'EM, copie identique (EB-013)
│   ├── src/pages/dev/              démonstration des composants, jamais en production
│   ├── src/lib/apiClient.ts        seul point d'appel vers l'API
│   ├── src/styles/                 tokens.css (seules couleurs autorisées), globals.css
│   └── tests/                      Vitest : fonctions pures + test d'architecture
├── api/                        # API (FastAPI)
│   ├── app/main.py                 application, routeurs
│   ├── app/core/                   config, security (connexion, droits), database
│   ├── app/modules/<module>/       routes.py, schemas.py, services.py, repositories.py
│   ├── app/utils/                  money.py : Decimal, jamais de float
│   ├── tests/                      pytest
│   └── docs/                       un guide par domaine
├── supabase/migrations/        # AAAAMMJJHHMM_description.sql, schémas bureau et tresorerie
├── docs/                        # cette documentation, docs/modules/<module>/ par module
└── .github/                     # CI (web, api, docs), modèle de PR
```

---

## 8. Choix techniques

| Sujet          | Choix                                                 | Pourquoi                                                        | Détail                                           |
| -------------- | ----------------------------------------------------- | --------------------------------------------------------------- | ------------------------------------------------ |
| Écrans         | React 18 + Vite, comme l'EM                           | Une seule pile à maintenir dans le Workspace                    | [0007](decisions/0007-react-vite.md)             |
| Accès base     | Le web passe toujours par l'API                       | Une seule porte, un seul endroit pour les règles de droit       | [0008](decisions/0008-frontend-passe-par-api.md) |
| Base           | Schémas `bureau` et `tresorerie` dans la base de l'EM | Les membres ne sont jamais recopiés                             | [0002](decisions/0002-schema-separe.md)          |
| Migrations     | Supabase CLI (SQL)                                    | Le schéma `public` reste à Alembic, chacun chez soi             | [`supabase/README.md`](../supabase/README.md)    |
| Environnements | dev et prod seulement                                 | Deux développeurs bénévoles, pas de base de préprod à maintenir | [0009](decisions/0009-pas-de-preprod.md)         |
| Connexion      | Google `@manssuetude.com`                             | Comptes déjà gérés par l'asso                                   | section 4                                        |

---

## 9. Limites connues

1. **Aucun module n'a encore d'écriture métier** : lot 0 en cours, seule la route `GET /api/v1/health`
   les routes du socle (connexion, droits, tâches planifiées) existent.
2. **La connexion Google n'est pas câblée** : la connexion se fait par code mail (EB-006,
   [décision 0015](decisions/0015-connexion-par-code.md)) ; Google arrivera à la fin (EB-107).
3. **Le module `tresorerie` est le plus documenté** : il hérite du travail déjà fait sur l'ancienne
   application de trésorerie (voir [`modules/tresorerie/`](modules/tresorerie/)). Les autres
   modules seront documentés au fur et à mesure du CDC EB v6.
