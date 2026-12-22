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
pip install -r requirements-dev.txt && cp .env.example .env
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

## Branches

- `main` : version stable, protégée, déployée en **production**.
- `develop` : branche d'intégration, déployée en **dev**.
- `feature/...` et `fix/...` : une branche par tâche, partant de `develop`, fusionnée par PR.

Pas de préprod : voir [`docs/decisions/0009-pas-de-preprod.md`](docs/decisions/0009-pas-de-preprod.md).

## Documentation

Point d'entrée pour toute IA de code et tout nouveau développeur : [`AGENTS.md`](AGENTS.md).
