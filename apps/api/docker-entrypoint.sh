#!/usr/bin/env bash
set -euo pipefail

cd /app/apps/api

PORT="${PORT:-8000}"

# /health and /v3/demo need no database, so an unreachable one must not stop the API: it starts
# without migrating, and /ready answers 503 until Postgres is back. A migration that fails on a
# reachable database still stops the container, so new code never runs on an old schema.
if [[ "${RUN_MIGRATIONS:-true}" == "true" ]]; then
  if python -m app.db_check; then
    echo "entrypoint: running alembic upgrade head"
    if ! alembic upgrade head; then
      echo "entrypoint: migration failed on a reachable database" >&2
      exit 1
    fi
  else
    echo "entrypoint: database unreachable, starting without migrations; restart once it is back" >&2
  fi
fi

echo "entrypoint: starting uvicorn on 0.0.0.0:${PORT}"
exec uvicorn app.main:app --host 0.0.0.0 --port "$PORT"
