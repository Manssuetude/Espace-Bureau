# Tests SQL

> Un script par migration. Ils vérifient les droits d'`eb_api` et d'`em_api`, la RLS, les triggers, les garde-fous financiers et les vues, sur une base vide. La CI les lance à chaque PR et à chaque push sur `develop` et `main` (EB-109).

## Ce que fait la CI

Job `sql` de [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml), sur un Postgres 17 jetable (la version de la dev) :

```mermaid
flowchart LR
  A[ci_bootstrap.sql<br/>rôles et schémas de Supabase] --> B[Migrations EM<br/>Alembic, develop d'espace-membre]
  B --> C[Migrations EB<br/>supabase/migrations]
  C --> D[Tests<br/>supabase/tests/*_test.sql]
```

À retenir : le job s'arrête à la première erreur. Il ne se connecte à aucune base distante et n'utilise aucun secret : `espace-membre` est public et se clone sans jeton. Si le job échoue pendant « Migrations EM », la cause est dans `develop` d'`espace-membre` ; le commit utilisé est affiché à l'étape « Clone espace-membre ».

Le job lance ensuite `api/tests/test_roles_db.py`, `api/tests/test_journal_db.py`, `api/tests/test_commissions_db.py`, `api/tests/test_parametres_db.py` et `api/tests/test_appareils_db.py` sur la même base, avec le rôle `eb_api` : les règles des écrans Rôles (EB-009), Commissions (EB-010) et Paramètres (EB-015), du journal d'audit (EB-012) et des notifications (EB-016) y sont testées par l'API, sur les vraies vues et les vrais triggers.

| Fichier                                | Rôle                                                                                         |
| -------------------------------------- | -------------------------------------------------------------------------------------------- |
| [`run_sql_tests.sh`](run_sql_tests.sh) | Enchaîne les quatre étapes, en CI comme en local. Refuse tout serveur distant                |
| [`ci_bootstrap.sql`](ci_bootstrap.sql) | Crée seulement ce que Supabase fournit d'habitude. Ne jamais le lancer sur une base Supabase |
| `*_test.sql`                           | Un script par migration, dans une transaction annulée. `OK` par contrôle, `ECHEC` sinon      |

Sur Supabase, `postgres` n'est pas superutilisateur. L'amorçage fait pareil, pour qu'un test vert en CI passe aussi en dev.

## Lancer les tests en local

Il faut `psql`, Python 3.12 et un serveur Postgres 17 **neuf** à chaque fois : les rôles sont communs à tout le serveur, et le script refuse un serveur où `postgres`, `eb_api` ou `em_api` existe déjà. À lancer depuis la racine du dépôt.

**1. Les migrations de l'EM** (une fois ; refaire le clone pour suivre `develop`) :

```bash
git clone --depth 1 --branch develop https://github.com/Manssuetude/espace-membre.git /tmp/espace-membre
python3.12 -m venv /tmp/espace-membre/venv
/tmp/espace-membre/venv/bin/pip install -r /tmp/espace-membre/api/requirements.txt
```

**2. Un serveur jetable, avec Docker :**

```bash
docker run --rm -d --name eb-sql -p 127.0.0.1:55432:5432 \
  -e POSTGRES_USER=supabase_admin -e POSTGRES_PASSWORD=jetable -e POSTGRES_DB=eb_test postgres:17
```

Ou sans Docker (macOS, `brew install postgresql@17`) :

```bash
export PATH="$(brew --prefix postgresql@17)/bin:$PATH" LC_ALL=C
initdb -D /tmp/eb-sql -U supabase_admin -A trust -E UTF8
pg_ctl -D /tmp/eb-sql -o "-p 55432 -c listen_addresses=127.0.0.1 -k /tmp" -l /tmp/eb-sql.log -w start
createdb -h 127.0.0.1 -p 55432 -U supabase_admin eb_test
```

**3. Les tests** (quelques secondes) :

```bash
PGPORT=55432 PGPASSWORD=jetable EM_API_DIR=/tmp/espace-membre/api \
  ALEMBIC=/tmp/espace-membre/venv/bin/alembic supabase/tests/run_sql_tests.sh
```

La dernière ligne doit être `OK : … migrations EB, … scripts de test`.

**4. Les tests d'API sur cette base** (depuis `api/`, environnement virtuel activé). Sans la variable, `pytest` les saute :

```bash
psql -h 127.0.0.1 -p 55432 -U supabase_admin eb_test -c "alter role eb_api password 'jetable'; alter role em_api password 'jetable'"
EB_TEST_DATABASE_URL=postgresql://eb_api:jetable@127.0.0.1:55432/eb_test \
  EM_TEST_DATABASE_URL=postgresql://em_api:jetable@127.0.0.1:55432/eb_test python -m pytest tests/test_roles_db.py tests/test_journal_db.py tests/test_commissions_db.py tests/test_parametres_db.py tests/test_appareils_db.py
```

**5. Jeter le serveur :** `docker stop eb-sql`, ou `pg_ctl -D /tmp/eb-sql stop && rm -r /tmp/eb-sql`.

## Écrire un test

- Un fichier `AAAAMMJJHHMM_description_test.sql`, du même nom que sa migration : il est pris en compte tout seul.
- Tout entre `begin;` et `rollback;`, avec des données fictives (domaine `example.test`).
- Un contrôle raté lève une exception (`raise exception 'ECHEC …'`).
- Avant un `set local role eb_api` (ou `em_api`), se donner l'option SET, annulée par le `rollback` : `grant eb_api to current_user with inherit false, set true;`.
- Chaque test tourne après **toutes** les migrations. Si une nouvelle migration change ce qu'un ancien test vérifie, la même PR met ce test à jour. La migration fusionnée, elle, n'est jamais modifiée.
