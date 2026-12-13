#!/usr/bin/env bash
set -euo pipefail

if [[ "${RUN_MIGRATIONS:-true}" == "true" ]]; then
  echo "Running Alembic migrations..."
  alembic upgrade head
fi

exec "$@"
