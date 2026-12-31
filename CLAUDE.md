# CLAUDE.md

Consignes pour **toute IA de code** qui lit ou modifie ce dépôt (Claude Code, Copilot, Cursor, Codex, Gemini, etc.) et
pour tout nouveau développeur. C'est le point d'entrée unique : [`AGENTS.md`](AGENTS.md) et [`GEMINI.md`](GEMINI.md) y
renvoient.

**À lire d'abord, dans cet ordre :**

1. [`README.md`](README.md) : installer, lancer, tester, déployer la dev ;
2. [`CONTRIBUTING.md`](CONTRIBUTING.md) : séries, branches, PR, migrations, backlog, usage d'une IA ;
3. [`docs/schema-workspace/`](docs/schema-workspace/README.md) : les tables partagées avec l'Espace Membre et qui écrit quoi ;
4. [`docs/decisions/`](docs/decisions/README.md) : pourquoi les choix ont été faits. Ne pas les rouvrir sans raison.

**Règles sans exception :**

- **Jamais la production** (projet Supabase `rbfjefhqlmujqxcogufu`) : ni connexion, ni migration, ni variable. Seul Wilfried
  y touche. Tout se fait sur la dev.
- **Aucun secret dans le chat**, dans le code, une PR ou une capture. Ne pas lire ni afficher un fichier `.env` rempli.
- **Aucune donnée réelle** de membre dans les tests, les exemples et les documents. Le dépôt est public.
- **Une IA n'applique aucune migration**, même en dev : elle l'écrit, la teste sur une base jetable et donne les commandes.
  Wilfried l'applique, puis la PR est fusionnée.
- **Plan avant le code** pour toute tâche qui touche la base : fichiers, migration, tests, et validation.
- **Une tâche à la fois** : une tâche du backlog, une branche, une PR.
- **Commits** : jamais de `Co-Authored-By` ni de signature d'IA. La CI refuse la PR.
- **Ne rien inventer** : une règle métier absente de la documentation se demande.

---

## 1. Le but du projet

L'**Espace Bureau (EB)** est l'application de gestion du Bureau de l'association Manssuétude. Elle
fait partie du **Manssuétude Workspace**, composé de deux applications développées en parallèle et
mises en production le même jour :

- **EM, Espace Membre** (dépôt `Manssuetude/espace-membre`) : ce que fait un membre. Possède le
  schéma `public` (migrations Alembic).
- **EB, Espace Bureau** (ce dépôt) : tout ce que fait le Bureau. Possède les schémas `bureau` et
  `tresorerie`.

Les deux partagent **une seule base Supabase**. Une action est codée dans une seule des deux
applications, jamais dupliquée.

Ce qui compte le plus, dans l'ordre :

1. **Sécurité des données** des membres.
2. **Exactitude** : l'argent (module trésorerie) comme les décisions du Bureau.
3. **Traçabilité** : chaque modification a un auteur et, pour une donnée financière, un motif.
4. **Simplicité** : petite équipe bénévole.

## 2. Lire avant de coder

| Pour                                  | Lire                                                                                                               |
| ------------------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| Comprendre le périmètre par module    | [`docs/besoin.md`](docs/besoin.md)                                                                                 |
| Voir comment tout s'enchaîne          | [`docs/architecture.md`](docs/architecture.md)                                                                     |
| Écrire une migration                  | [README, section « Migrations »](README.md#migrations) et [`supabase/README.md`](supabase/README.md)               |
| Savoir comment coder                  | [`docs/charte-codage.md`](docs/charte-codage.md) et [`docs/conventions.md`](docs/conventions.md)                   |
| Savoir quoi faire et dans quel ordre  | [backlog (Google Sheet)](https://docs.google.com/spreadsheets/d/1Tetfd3cV0ZIY6Fl_vH0OW929VuKNFaqWArpgcHeF3aI/edit) |
| Comprendre un mot métier              | [`docs/glossaire.md`](docs/glossaire.md)                                                                           |
| Droits, secrets, données personnelles | [`docs/securite-donnees.md`](docs/securite-donnees.md)                                                             |
| Branches, commits, ouvrir une PR      | [`CONTRIBUTING.md`](CONTRIBUTING.md) et [`docs/qualite.md`](docs/qualite.md)                                       |
| Savoir pourquoi un choix a été fait   | [`docs/decisions/`](docs/decisions/)                                                                               |
| Règles métier de la trésorerie        | [`docs/modules/tresorerie/`](docs/modules/tresorerie/)                                                             |

## 3. Le dépôt

- **`web/`** : React 18, TypeScript strict, Vite, React Router, TanStack Query, axios. Écrans.
  **Lit et écrit uniquement par l'API**, jamais Supabase directement, jamais de clé Supabase.
- **`api/`** : FastAPI, Python 3.12. Un dossier par module (`app/modules/<module>/`), toutes les
  écritures, les règles métier, les appels à Stripe, Resend, Google.
- **`supabase/migrations/`** : migrations SQL des schémas `bureau` et `tresorerie`.
- **`docs/`** : la documentation ci-dessus, et `docs/modules/<module>/` par module.

Base : projet Supabase partagé avec l'Espace Membre (`manssuetude-dev` en dev). Le schéma `public`
appartient à l'Espace Membre (Alembic) : **ne jamais y créer ni modifier une table, une colonne ou
une contrainte**. Les migrations EB n'y posent que des droits (grants) et les triggers d'audit des
24 tables écrites par le Bureau ([README, section « Migrations »](README.md#migrations)).

```
web : Page (src/app/) → hook de données (src/modules/<module>/) → apiClient → API
      Composant commun (src/components/) : props uniquement, jamais Supabase, jamais l'API

api : Route (modules/<module>/routes.py) → Dépendances (core/security.py, droits)
      → Schéma Pydantic → Service → Repository (seul endroit avec du SQL) → Base
      Les modules s'appellent directement entre eux, dans la même transaction.
```

## 4. Commandes

```bash
# web/
npm run dev | typecheck | lint | format:check | test | build

# api/  (environnement virtuel activé)
uvicorn app.main:app --reload
ruff check . && ruff format --check .
pytest

# racine
npm run docs:check
supabase/tests/run_sql_tests.sh   # Postgres jetable, voir supabase/tests/README.md
```

La CI (`web`, `api`, `sql`, `docs`, `gitleaks`, `commit-messages`) relance tout à chaque pull request et à
chaque push vers `develop` ou `main`. Une PR n'est fusionnée qu'avec une CI verte
([`CONTRIBUTING.md`](CONTRIBUTING.md) §5).

## 5. Règles à ne jamais casser

1. **Argent** : centimes entiers côté web (`web/src/utils/money.ts`), `Decimal` côté API
   (`api/app/utils/money.py`), partout où un module manipule de l'argent. Jamais de `float`.
2. **Aucune suppression** de donnée financière : annulation avec motif. Toute modification d'une
   opération exige un motif, écrit au journal d'audit.
3. **Webhooks** (Stripe, Resend) : signature vérifiée d'abord, traitement idempotent.
4. **Dates** : calcul « du jour » en `Europe/Paris`.
5. **Droits** : RLS sur chaque table en seconde protection ; l'API revérifie toujours le droit du
   module. Le frontend ne détient aucune clé secrète.
6. **Pas de `any`** en TypeScript ; annotations obligatoires en Python.
7. **Couleurs** : uniquement les variables de `web/src/styles/tokens.css`, en clair seulement
   jusqu'à la refonte visuelle (COM-027).
   Les composants communs avec l'EM (`web/src/components/common/`) ont leur propre `tokens.css` ; ce
   dossier se modifie dans les deux dépôts ([`CONTRIBUTING.md`](CONTRIBUTING.md) §7).
8. **Termes métier** : noms du dictionnaire de données du module concerné, sans accent, jamais
   traduits. Le reste du code est en anglais.
9. **Calculs dans la base** : les calculs partagés sont des vues SQL ; ne pas les recalculer dans
   le code.
10. **Données réelles** : jamais dans les tests, maquettes ou exemples. En local, base de dev et
    clés de test uniquement.

## 6. Comment travailler

- **Une tâche = un identifiant** du [backlog](https://docs.google.com/spreadsheets/d/1Tetfd3cV0ZIY6Fl_vH0OW929VuKNFaqWArpgcHeF3aI/edit)
  unique : `EB-xxx` (Espace Bureau), `EM-xxx` (Espace Membre), `COM-xxx` (commun aux deux). Le
  Sheet est la seule source : pas de copie, pas de ticket GitHub Projects. Vérifier les dépendances
  d'une tâche avant de commencer.
- **Base** : une évolution = une nouvelle migration `supabase/migrations/AAAAMMJJHHMM_description.sql`,
  jamais modifiée après fusion. Chaque table : RLS, droit vérifié par action, trigger d'audit,
  `created_at`, `updated_at`. Voir [`supabase/README.md`](supabase/README.md).
- **Tests** : chaque règle métier documentée a un test qui la couvre.
- **Documentation** : une tâche n'est terminée que si sa doc l'est (règle du module, guide d'API
  dans `api/docs/`, décision dans `docs/decisions/` si structurante). Schémas Mermaid suivis d'un
  paragraphe « À retenir ». Pas de tiret cadratin dans les textes.
- **Branches** : une série de tâches a sa branche `serie/<nom-court>`, créée depuis `develop`. Chaque
  tâche a sa branche `feature/<ID>-court` ou `fix/<ID>-court` (`feature/EB-025-seances`), fusionnée par
  PR dans la série. À la fin, une seule PR de la série vers `develop`, puis un déploiement de la dev
  ([README](README.md#déployer-la-dev)). `main` ne reçoit que des PR depuis `develop`.
- **Commits** : `type(ID): message`, types `feat`, `fix`, `docs`, `chore`, `refactor`, `test`
  (`feat(EB-025): refuse a payment on a closed financial year`). Aucune mention `Co-Authored-By` ni
  signature d'IA : seul l'auteur humain apparaît, et la CI le vérifie.
- Détail et cas particuliers (plusieurs tâches, commit fautif, secrets) : [`CONTRIBUTING.md`](CONTRIBUTING.md).
- **Langue** : documentation, messages d'erreur et textes d'écran en français.

## 7. État actuel

Les lots 0 (base commune) et 1 (reprise de l'existant) sont codés, ainsi que l'essentiel du lot 2 (Intégration).
L'avancement tâche par tâche est dans le [backlog](https://docs.google.com/spreadsheets/d/1Tetfd3cV0ZIY6Fl_vH0OW929VuKNFaqWArpgcHeF3aI/edit),
jamais ici.

| Module (`api/app/modules/`)                                   | État                                                    |
| ------------------------------------------------------------- | ------------------------------------------------------- |
| `socle`, `seances`, `secretariat`, `integration`              | En place                                                |
| `annonces`, `pilotage`, `tresorerie`, `engagement`, `projets` | Dossiers prêts, à remplir : l'écran affiche « Bientôt » |

## 8. Propre à Claude Code

Après une action importante (fonctionnalité, décision d'architecture, refactor, migration, configuration), ajouter une
entrée dans `HISTORY.md` à la racine, qui n'est pas versionné : date `AAAA-MM-JJ`, résumé et raison, fichiers créés,
modifiés ou supprimés. Ignorer les retouches mineures.
