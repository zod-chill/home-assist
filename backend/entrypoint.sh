#!/usr/bin/env bash
# Container entrypoint: bring the schema up to date, then exec the CMD.
set -euo pipefail

uv run alembic upgrade head

exec "$@"
