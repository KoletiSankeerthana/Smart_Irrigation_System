#!/usr/bin/env bash
set -euo pipefail

echo "[KrishiJal Backend] Running Alembic database schema migration check..."
alembic upgrade head

echo "[KrishiJal Backend] Starting Uvicorn (single worker for background alert monitor safety)..."
exec uvicorn app.main:app \
  --host "${BACKEND_HOST:-0.0.0.0}" \
  --port "${PORT:-${BACKEND_PORT:-8000}}" \
  --workers 1 \
  --proxy-headers \
  --forwarded-allow-ips="*"
