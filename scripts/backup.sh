#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
ENV_FILE="$REPO_ROOT/.env"

if [[ ! -f "$ENV_FILE" ]]; then
  echo "ERROR: .env file not found at $ENV_FILE" >&2
  exit 1
fi

set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a

POSTGRES_USER="${POSTGRES_USER:-shadow_user}"
POSTGRES_DB="${POSTGRES_DB:-shadowdebt}"
API_BASE="${API_BASE:-http://127.0.0.1:54316/api}"
DATE="$(date +%Y%m%d_%H%M%S)"
OUT_DIR="$REPO_ROOT/backups/cli_$DATE"
mkdir -p "$OUT_DIR"

echo "Starting Shadow Debt backup -> $OUT_DIR"

# 1. PostgreSQL dump
SQL_FILE="$OUT_DIR/db_$DATE.sql"
docker exec shadowdebt_db pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB" > "$SQL_FILE"
[[ -s "$SQL_FILE" ]] || { echo "ERROR: SQL dump is empty!" >&2; exit 1; }

# 2. Uploads archive
UPLOADS_ARCHIVE="$OUT_DIR/uploads_$DATE.tar.gz"
if [[ -d "$REPO_ROOT/backend/uploads" ]]; then
  tar -czf "$UPLOADS_ARCHIVE" -C "$REPO_ROOT/backend/uploads" .
  [[ -s "$UPLOADS_ARCHIVE" ]] || { echo "ERROR: Uploads archive is empty!" >&2; exit 1; }
else
  echo "WARNING: $REPO_ROOT/backend/uploads does not exist; skipping uploads archive."
fi

# 3. Authenticated API backup trigger
if [[ -n "${ADMIN_USERNAME:-}" && -n "${ADMIN_PASSWORD:-}" ]]; then
  TOKEN="$(curl -fsS -X POST "$API_BASE/auth/login" \
    -H "Content-Type: application/json" \
    -d "{\"username\":\"$ADMIN_USERNAME\",\"password\":\"$ADMIN_PASSWORD\"}" \
    | python3 -c "import sys, json; print(json.load(sys.stdin)['access_token'])")"

  API_RESP="$OUT_DIR/api_backup_$DATE.json"
  curl -fsS -X POST "$API_BASE/backup/run" \
    -H "Authorization: Bearer $TOKEN" > "$API_RESP"
  [[ -s "$API_RESP" ]] || { echo "ERROR: API backup response is empty!" >&2; exit 1; }
  echo "API full backup triggered: $(cat "$API_RESP")"
else
  echo "NOTE: Set ADMIN_USERNAME and ADMIN_PASSWORD in .env (or export them) to also trigger /api/backup/run."
fi

echo "Backup complete:"
ls -lh "$OUT_DIR"
