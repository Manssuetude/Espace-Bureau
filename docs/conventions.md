# Conventions

> Format des routes et des erreurs d'API, nommage. Les branches, commits et pull requests, communs à
> l'EM et à l'EB, sont dans [`CONTRIBUTING.md`](../CONTRIBUTING.md). Les règles de code (couches,
> argent, tests) sont dans [`charte-codage.md`](charte-codage.md).

---

## 1. Routes de l'API

```
route → droits (dependencies) → validation (schemas) → service → réponse
```

- Préfixe `/api/v1`. Noms de ressources au pluriel : `/api/v1/seances`, `/api/v1/paiements`.
- Une route par action, dans `app/modules/<module>/routes.py`.
- La route de la tâche planifiée (`GET /api/v1/cron/tick`) exige toujours l'en-tête
  `Authorization: Bearer <CRON_SECRET>`, comparé à temps constant. Sans `CRON_SECRET` configuré,
  elle est fermée, même en local. Le lancement manuel est `POST /api/v1/cron/run` : admin, dev
  seulement ([décision 0016](decisions/0016-taches-planifiees.md)).
- Chaque domaine a son guide dans `api/docs/`, écrit en même temps que ses routes (gabarit :
  [`api/docs/_GABARIT_GUIDE_API.md`](../api/docs/_GABARIT_GUIDE_API.md)).

## 2. Erreurs de l'API

Réponse unique : `{ "code": "paiement_deja_rattache", "message": "Texte lisible en français" }`.

| Statut | `code`                    | Quand                                                                                         |
| ------ | ------------------------- | --------------------------------------------------------------------------------------------- |
| 401    | `non_connecte`            | Session absente, expirée, révoquée ou inactive depuis 24 h                                    |
| 401    | `code_invalide`           | Code de connexion faux                                                                        |
| 401    | `code_expire`             | Code de connexion expiré, déjà utilisé ou remplacé                                            |
| 403    | `adresse_non_manssuetude` | Adresse hors `@manssuetude.com` (« Utilise ton adresse Manssuétude »)                         |
| 403    | `acces_refuse`            | Pas d'accès à l'EB (sans dire pourquoi)                                                       |
| 403    | `droit_insuffisant`       | Pas le niveau requis sur le module, sans détail ([`require_right`](../api/docs/SOCLE_API.md)) |
| 403    | `origine_refusee`         | Requête qui écrit, venue d'une autre adresse que l'EB                                         |
| 401    | `secret_invalide`         | Tâche planifiée ou appel du site : secret absent, faux ou non configuré                       |
| 404    | `introuvable`             | Ressource inexistante (et `POST /api/v1/cron/run` hors dev)                                   |
| 404    | `tache_inconnue`          | Lancement manuel d'une tâche planifiée qui n'existe pas                                       |
| 422    | `motif_obligatoire`       | Raison absente ou vide sur un changement qui en exige une                                     |
| 422    | `donnees_invalides`       | Corps refusé par la validation                                                                |
| 429    | `trop_essais`             | 5 codes faux (blocage 15 min) ou 5 codes demandés dans l'heure                                |
| 429    | `plafond_atteint`         | 50 nouvelles demandes du site en 24 heures                                                    |
| 503    | `envoi_indisponible`      | Envoi du code impossible (Resend non configuré hors local)                                    |
| 503    | `connexion_indisponible`  | `AUTH_SECRET` absent                                                                          |

Codes propres à l'écran Rôles (`409 dernier_admin`, `409 role_utilise`, etc.) :
[SOCLE_API, « Rôles et droits »](../api/docs/SOCLE_API.md#8-rôles-et-droits-eb-009).

Les détails internes (SQL, Stripe, trace Python) ne sortent jamais dans une réponse.

## 3. Nommage

Un terme métier garde le nom du dictionnaire de données du module concerné, sans accent
(`echeance`, `mouvement`, `paiement`). On ne traduit pas, on n'invente pas de synonyme. Le reste du
code (verbes, technique) est en anglais.

| Élément (web, TS) | Convention       | Exemple            |
| ----------------- | ---------------- | ------------------ |
| Composant React   | `PascalCase.tsx` | `SeancesTable.tsx` |
| Hook              | `useXxx.ts`      | `useSeances.ts`    |
| Fonction          | verbe explicite  | `listSeances`      |

| Élément (api, Python) | Convention                                         | Exemple        |
| --------------------- | -------------------------------------------------- | -------------- |
| Module                | `snake_case.py`                                    | `routes.py`    |
| Classe                | `PascalCase`                                       | `SeanceCreate` |
| Fonction              | `snake_case`, verbe explicite                      | `creer_seance` |
| Schéma Pydantic       | suffixe selon l'usage : `Create`, `Update`, `Read` | `SeanceRead`   |

Base de données : `snake_case`, au singulier, en français. Une colonne de date d'instant finit par
`_le` ou `_at`, une référence par `_id`.

## 4. Branches, commits et pull requests

Communs à l'Espace Membre et à l'Espace Bureau : [`CONTRIBUTING.md`](../CONTRIBUTING.md), sections 1
à 3. En bref :

- branches `feature/<ID>-court` et `fix/<ID>-court`, créées depuis `develop` :
  `feature/EB-025-paiements` ;
- commits `type(ID): message` : `feat(EB-025): refuse a payment on a closed financial year` ;
- aucune mention `Co-Authored-By` ni signature d'outil : seul l'auteur humain apparaît ;
- pull requests vers `develop`, avec le [modèle](../.github/pull_request_template.md) rempli et la
  CI verte (`web`, `api`, `docs`, `gitleaks`, `commit-messages`).

Les commits antérieurs à cette règle gardent leur format (`feat: EB-025 ...`).
