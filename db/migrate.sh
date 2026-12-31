#!/usr/bin/env bash
# Apply the Alembic migrations against a running Postgres.
#
#   ./db/migrate.sh              # upgrade to head
#   ./db/migrate.sh downgrade    # extra args are passed to alembic
#
# Reads DATABASE_URL if set; otherwise assumes the compose db on
# localhost:5432. Run from the repository root or from anywhere — the
# script locates backend/alembic.ini relative to itself.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export DATABASE_URL="${DATABASE_URL:-postgresql+psycopg://home_assist:home_assist@localhost:5432/home_assist}"

cd "$REPO_ROOT/backend"
exec uv run alembic "$@"
