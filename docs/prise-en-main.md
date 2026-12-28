# Prise en main

> De zéro à l'application qui tourne en local, en une heure.

---

## 1. Avant de commencer

Il te faut :

- un compte `@manssuetude.com` et l'accès au dépôt GitHub ;
- Node 22 (`node -v`) et Python 3.12 (`python3 --version`) ;
- l'accès à la **base de dev** (`manssuetude-dev`), demandé à Wilfried. Jamais la production en
  local ;
- l'accès au [CDC EB v6](https://docs.google.com/document/d/1EowPXGnUQRkTLvzs_KU83Y9NkAFKCxUOx9iHrjEeKGs/edit)
  et au [backlog](https://docs.google.com/spreadsheets/d/1Tetfd3cV0ZIY6Fl_vH0OW929VuKNFaqWArpgcHeF3aI/edit).

À lire d'abord : le [README](../README.md), [`AGENTS.md`](../AGENTS.md), le [glossaire](glossaire.md).

---

## 2. Récupérer le dépôt

```bash
git clone https://github.com/Manssuetude/Espace-Bureau.git
cd Espace-Bureau
git checkout develop
npm install          # installe Husky et les hooks Git
```

---

## 3. Lancer l'API

```bash
cd api
python3 -m venv .venv
source .venv/bin/activate          # Windows : .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env               # renseigner les valeurs de dev
uvicorn app.main:app --reload
```

Vérifier : <http://localhost:8000/api/v1/health> répond `{"status": "ok"}`, la documentation est
sur <http://localhost:8000/api/docs>.

---

## 4. Lancer le web

```bash
cd web
npm install
cp .env.example .env.local         # renseigner les valeurs de dev
npm run dev
```

Ouvrir <http://localhost:5173>.

---

## 5. Vérifier que tout est vert

```bash
cd web && npm run typecheck && npm run lint && npm test && cd ..
cd api && ruff check . && pytest && cd ..
npm run docs:check
```

---

## 6. Première contribution

1. Choisir une tâche dans le backlog (Google Sheet), identifiant `EB-xxx` ou `COM-xxx`.
2. Lire la section du CDC EB v6 citée dans la tâche et la documentation du module concerné sous
   `docs/`.
3. Créer une branche `feature/<ID>-court` ou `fix/<ID>-court` depuis `develop`
   ([`CONTRIBUTING.md`](../CONTRIBUTING.md)), par exemple `feature/EB-025-paiements`.
4. Coder en suivant la [charte](charte-codage.md) et les [conventions](conventions.md), avec les
   tests.
5. Mettre à jour la documentation concernée.
6. Commiter au format `type(ID): message`, sans `Co-Authored-By`, puis ouvrir la PR vers
   `develop` avec le modèle et attendre la relecture et la CI.

---

## 7. Problèmes fréquents

| Symptôme                            | Cause probable                  | Solution                                 |
| ----------------------------------- | ------------------------------- | ---------------------------------------- |
| Le commit échoue sur `ruff`         | `api/.venv` absent              | Créer l'environnement virtuel (étape 3)  |
| Les pages sont vides                | Pas de droit sur la base de dev | Demander à Wilfried de donner les droits |
| `VITE_API_BASE_URL est obligatoire` | `.env.local` manquant           | Étape 4                                  |

---

← [qualite.md](qualite.md) · Retour au [README](../README.md)
