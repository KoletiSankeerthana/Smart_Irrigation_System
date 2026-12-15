#!/usr/bin/env bash
set -euo pipefail

# Requires DATABASE_URL or PGHOST/PGUSER/PGDATABASE/PGPASSWORD environment variables
BACKUP_DIR="${BACKUP_DIR:-./backups}"
mkdir -p "$BACKUP_DIR"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_FILE="${BACKUP_DIR}/krishijal_${STAMP}.dump"

if [[ -n "${DATABASE_URL:-}" ]]; then
  pg_dump --format=custom --no-owner --no-acl --file="$OUT_FILE" "$DATABASE_URL"
else
  pg_dump --format=custom --no-owner --no-acl --file="$OUT_FILE"
fi

echo "Backup written: $OUT_FILE"
