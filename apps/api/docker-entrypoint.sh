#!/usr/bin/env bash
set -euo pipefail

cd /app/apps/api

PORT="${PORT:-8000}"

if [[ "${RUN_MIGRATIONS:-true}" == "true" ]]; then
  echo "entrypoint: running alembic upgrade head"
  if ! alembic upgrade head; then
    echo "entrypoint: migration failed — check DATABASE_URL and Supabase network access" >&2
    exit 1
  fi
fi

echo "entrypoint: starting uvicorn on 0.0.0.0:${PORT}"
exec uvicorn app.main:app --host 0.0.0.0 --port "$PORT"
