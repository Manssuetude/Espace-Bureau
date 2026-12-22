# Conventions

> Format des routes et des erreurs d'API, nommage, branches, commits, pull requests. Les règles de
> code (couches, argent, tests) sont dans [`charte-codage.md`](charte-codage.md).

---

## 1. Routes de l'API

```
route → droits (dependencies) → validation (schemas) → service → réponse
```

- Préfixe `/api/v1`. Noms de ressources au pluriel : `/api/v1/seances`, `/api/v1/paiements`.
- Une route par action, dans `app/modules/<module>/routes.py`.
- Les routes appelées par la tâche planifiée (`/api/v1/cron/tick`) exigent l'en-tête
  `Authorization: Bearer <CRON_SECRET>`, sauf en développement (`ENVIRONMENT=development`).
- Chaque domaine a son guide dans `api/docs/`, écrit en même temps que ses routes (gabarit :
  [`api/docs/_GABARIT_GUIDE_API.md`](../api/docs/_GABARIT_GUIDE_API.md)).

## 2. Erreurs de l'API

Réponse unique : `{ "code": "paiement_deja_rattache", "message": "Texte lisible en français" }`.

| Statut | `code`              | Quand                              |
| ------ | ------------------- | ---------------------------------- |
| 401    | `non_connecte`      | Jeton absent, expiré ou invalide   |
| 403    | `droit_insuffisant` | Pas le niveau requis sur le module |
| 404    | `introuvable`       | Ressource inexistante              |
| 422    | `donnees_invalides` | Corps refusé par la validation     |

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

## 4. Branches

- `main` : version stable, protégée, déployée en **production**.
- `develop` : branche d'intégration, déployée en **dev**.
- `feature/<nom-court>` et `fix/<nom-court>` : une branche par tâche, créée depuis `develop`,
  fusionnée par pull request vers `develop`.

## 5. Commits

| Préfixe     | Usage                                       |
| ----------- | ------------------------------------------- |
| `feat:`     | Nouvelle fonctionnalité                     |
| `fix:`      | Correction de bug                           |
| `refactor:` | Refactoring sans changement de comportement |
| `docs:`     | Documentation uniquement                    |
| `test:`     | Ajout ou modification de tests              |
| `chore:`    | Maintenance, configuration, dépendances     |

L'identifiant de tâche du backlog unique suit le préfixe : `feat: EB-025 ...`, `docs: COM-008 ...`.

Aucune mention `Co-Authored-By` ni signature d'outil : seul l'auteur humain apparaît.

## 6. Pull requests

Chaque PR (vers `develop` ou `main`) remplit le [modèle](../.github/pull_request_template.md) :
identifiant de tâche, ce qui change, migration oui ou non, tests faits, documentation mise à jour.
Une PR reste petite : une tâche du backlog, rarement plus. La CI (`web`, `api`, `docs`) doit être
verte avant fusion.
