#!/usr/bin/env bash
# Tests SQL de l'EB sur une base Postgres vide et jetable (EB-109). Même script en CI et en local.
#   amorçage -> migrations EM (Alembic) -> migrations EB -> supabase/tests/*_test.sql
# S'arrête à la première erreur. Mode d'emploi : supabase/tests/README.md.
#
# Variables :
#   EM_API_DIR         dossier api/ d'un clone d'espace-membre (obligatoire)
#   ALEMBIC            commande alembic (défaut : alembic)
#   PGHOST, PGPORT     serveur jetable, local uniquement (défaut : 127.0.0.1, 5432)
#   PGDATABASE         base vide (défaut : eb_test)
#   PGPASSWORD         mot de passe du superutilisateur supabase_admin
#   POSTGRES_PASSWORD  mot de passe donné au rôle postgres (défaut : tiré au hasard)
set -euo pipefail

fail() {
  echo "ERREUR : $*" >&2
  exit 1
}

export PGHOST="${PGHOST:-127.0.0.1}" PGPORT="${PGPORT:-5432}" PGDATABASE="${PGDATABASE:-eb_test}"
: "${EM_API_DIR:?dossier api/ d\'un clone d\'espace-membre}"
alembic_cmd="${ALEMBIC:-alembic}"
root="$(cd "$(dirname "$0")/../.." && pwd)"

# Jamais une base distante : ni dev, ni prod.
case "$PGHOST" in
  localhost | 127.0.0.1 | ::1) ;;
  *) fail "PGHOST=$PGHOST refusé, ces tests ne tournent que sur un Postgres local et jetable" ;;
esac
unset PGHOSTADDR PGSERVICE PGSERVICEFILE PGOPTIONS PGUSER
[ -f "$EM_API_DIR/alembic.ini" ] || fail "pas d'alembic.ini dans EM_API_DIR=$EM_API_DIR"

existing="$(psql -XAt -U supabase_admin -c \
  "select string_agg(rolname, ', ') from pg_roles where rolname in ('postgres', 'eb_api', 'em_api')")"
[ -z "$existing" ] || fail "serveur déjà utilisé (rôles $existing) : repartir d'un serveur neuf"

echo "Postgres $(psql -XAt -U supabase_admin -c 'show server_version')"

postgres_password="${POSTGRES_PASSWORD:-$(openssl rand -hex 24)}"
echo "== Amorçage"
psql -Xq -U supabase_admin -v postgres_password="$postgres_password" -f "$root/supabase/tests/ci_bootstrap.sql"

# Tout le reste avec postgres, comme en dev.
export PGUSER=postgres PGPASSWORD="$postgres_password"

echo "== Migrations EM (Alembic)"
# DATABASE_URL vide : ni la variable du poste ni un .env d'espace-membre ne peuvent viser une base distante.
(
  cd "$EM_API_DIR"
  DATABASE_URL="" ENVIRONMENT=development SECRET_KEY=jetable \
    LOCAL_DB_HOST="$PGHOST" LOCAL_DB_PORT="$PGPORT" LOCAL_DB_NAME="$PGDATABASE" \
    LOCAL_DB_USER="$PGUSER" LOCAL_DB_PASSWORD="$PGPASSWORD" \
    "$alembic_cmd" upgrade head
)

shopt -s nullglob
migrations=("$root"/supabase/migrations/*.sql)
tests=("$root"/supabase/tests/*_test.sql)
[ "${#migrations[@]}" -gt 0 ] || fail "aucune migration trouvée"
[ "${#tests[@]}" -gt 0 ] || fail "aucun test trouvé"

echo "== Migrations EB"
for file in "${migrations[@]}"; do
  echo "-- $(basename "$file")"
  psql -Xq -v ON_ERROR_STOP=1 -f "$file"
done

echo "== Tests"
for file in "${tests[@]}"; do
  echo "-- $(basename "$file")"
  psql -Xq -v ON_ERROR_STOP=1 -o /dev/null -f "$file"
done

echo "OK : ${#migrations[@]} migrations EB, ${#tests[@]} scripts de test"
