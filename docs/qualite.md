# Quality gates

> Ce qu'il faut vérifier avant d'ouvrir une PR, et quand une tâche est vraiment terminée.

---

## 1. Commandes obligatoires avant une PR

**web**

```bash
cd web
npm run typecheck
npm run lint
npm run format:check
npm test
npm run build
```

**api**

```bash
cd api
ruff check .
ruff format --check .
pytest
```

**docs** (à la racine)

```bash
npm run docs:check
```

La CI relance tout. Le hook `pre-push` lance une partie (typecheck web, ruff check) pour éviter
les allers-retours ; les suites complètes restent dans la CI.

---

## 2. Définition de « terminé »

Une tâche est terminée quand **tout** est vrai :

- [ ] Le comportement correspond au CDC EB v6 et à la documentation du module concerné.
- [ ] Les montants, s'il y en a, sont exacts au centime, sans `float`.
- [ ] Les droits sont vérifiés dans l'API, et la RLS couvre toute nouvelle table.
- [ ] Aucune suppression de donnée financière ; toute modification a un motif.
- [ ] Les tests couvrent la règle métier.
- [ ] La CI est verte (`web`, `api`, `sql`, `docs`, `gitleaks`, `commit-messages`).
- [ ] La documentation est à jour : règle du module, guide d'API, décision si structurante.
- [ ] Pour un écran : utilisable sur téléphone (thème clair seulement jusqu'à la refonte, COM-027).
- [ ] Pour une migration : testée en local avec son script de `supabase/tests/`, appliquée en dev
      par Wilfried avant la fusion ([README, section « Migrations »](../README.md#migrations)), documentation du
      module mise à jour.
- [ ] La PR est relue et approuvée.

---

## 3. Outils et réglages

| Outil      | Où        | Réglage clé                                                  |
| ---------- | --------- | ------------------------------------------------------------ |
| TypeScript | web       | `strict`, `allowJs: false`, alias `@/`                       |
| ESLint     | web       | flat config, `no-explicit-any` en erreur, `--max-warnings=0` |
| Prettier   | web, docs | largeur 120, guillemets doubles, virgules finales            |
| Tests web  | web       | Vitest, fichiers `tests/**/*.test.ts` et `.test.mjs`         |
| ruff       | api       | largeur 120, règles `E F I N UP B ANN S DTZ`                 |
| pytest     | api       | `tests/`                                                     |

---

## 4. Tests garde-fous

`web/tests/architecture.test.mjs` échoue si :

- un fichier de `src/` contient un `any` explicite ;
- `src/` importe Supabase ;
- une clé secrète (`SERVICE_ROLE`, Stripe, Resend, Google) apparaît côté web ;
- une couleur est écrite en dur hors de `tokens.css`.

`api/app/utils/money.py` refuse tout `float` comme montant.

On ajoute un garde-fou dès qu'une erreur de relecture revient deux fois.

---

## 5. Couverture attendue

| Partie           | Attendu                                                           |
| ---------------- | ----------------------------------------------------------------- |
| Calculs d'argent | 100 % des fonctions, cas limites compris (centime, arrondi, zéro) |
| Règles métier    | Au moins un test par règle documentée du module concerné          |
| Webhooks         | Événement rejoué deux fois, signature invalide, cas inconnu       |
| Écrans           | Fonctions d'affichage pures ; pas de test de rendu au départ      |

---

← [conventions.md](conventions.md) · Suite → [prise-en-main.md](prise-en-main.md)
