# KrishiJal Production Deployment, Docker & Operations Guide

## 1. Architecture Summary
KrishiJal consists of three deployable components:
- **Frontend (`Dockerfile`)**: Next.js 14 App Router (`output: standalone`) serving SSR/static pages, PWA assets (`/sw.js`, `/manifest.json`), and `/backend-api/*` server-side rewrites via `BACKEND_INTERNAL_URL`.
- **Backend + Worker (`backend/Dockerfile`)**: FastAPI ASGI API (`uvicorn --workers 1 --proxy-headers`) running ML inference (Random Forest, Gradient Boosting, PyTorch LSTM), PDF generation (fpdf2 + matplotlib), telemetry ingestion (ESP32/Wokwi), notifications (Web Push, Resend, Telegram), and the single-instance background alert monitoring thread (`alert_monitor.py`).
- **PostgreSQL (`postgres:16-alpine` or managed PostgreSQL 16+)**: Persistent relational storage managed with Alembic (`backend/alembic/`).

> **Important Single-Worker Constraint:** Keep `--workers 1` (or disable `ALERT_MONITOR_ENABLED=false` on extra replicas and run one dedicated monitor process) so the background alert monitor does not evaluate duplicate cycles concurrently.

---

## 2. Local Development Setup
1. **Backend:**
   ```powershell
   cd backend
   copy .env.example .env
   .\venv\Scripts\python.exe -m alembic upgrade head
   .\venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```
2. **Frontend:**
   ```powershell
   copy .env.example .env.local
   npm install
   npm run dev
   ```
   Open `http://localhost:3000`.

---

## 3. Docker & Docker Compose Setup
1. Create a root `.env` (or export variables) for Compose secrets (`JWT_SECRET_KEY`, `POSTGRES_PASSWORD`, optional API keys). Never commit real `.env` files.
2. Validate Compose syntax:
   ```bash
   docker compose config
   ```
3. Build and start all services (`postgres`, `backend`, `frontend`):
   ```bash
   docker compose up -d --build
   ```
4. Verify container health and endpoints:
   ```bash
   docker compose ps
   curl -fsS http://localhost:8000/health
   curl -fsS http://localhost:8000/api/system/health
   curl -I http://localhost:3000/reports
   ```
5. Verify PostgreSQL persistence across restarts:
   ```bash
   docker compose restart postgres backend
   ```
   Data persists in `krishijal_postgres_data`, and ML artifacts/datasets persist in `krishijal_ml_models` and `krishijal_ml_data`.

---

## 4. Environment Variable Reference
See [.env.production.example](../.env.production.example) and [backend/.env.production.example](../backend/.env.production.example).

| Variable | Side | Required in Prod | Description |
|---|---|---|---|
| `ENVIRONMENT` | Backend | Yes | Set to `production` to enforce strict JWT/DB/CORS validation and disable localhost wildcard CORS. |
| `DATABASE_URL` | Backend | Yes | PostgreSQL URI (`postgresql://user:pass@host:5432/db`). SQLite fallback is blocked in production. |
| `JWT_SECRET_KEY` | Backend | Yes | Strong random secret (`>= 24` chars). Default dev key causes startup failure in production. |
| `CORS_ALLOWED_ORIGINS` | Backend | Yes | Explicit comma-separated HTTPS frontend origins (e.g., `https://krishijal.example`). |
| `FRONTEND_APP_URL` | Backend | Yes | Public HTTPS frontend URL for links in Resend emails and notifications. |
| `BACKEND_PUBLIC_URL` | Backend | Yes | Public HTTPS API URL used by ESP32/Wokwi and webhooks. |
| `NEXT_PUBLIC_API_BASE_URL` | Frontend | Build-time | Public API origin, or `""` to use same-origin `/backend-api` proxy rewrites. |
| `BACKEND_INTERNAL_URL` | Frontend | Server | Internal SSR rewrite target (`http://backend:8000` in Compose). |
| `ML_SAVED_MODELS_DIR` | Backend | Optional | Persistent directory override for `.joblib` / `.pt` artifacts. |
| `ML_DATA_DIR` | Backend | Optional | Persistent directory override for MLflow DB, datasets, and artifacts. |
| `ALERT_MONITOR_ENABLED` | Backend | Optional | `true` on primary single-worker instance; `false` on additional API replicas. |
| `SARVAM_API_KEY`, `RESEND_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET`, `VAPID_*`, `OPENWEATHER_API_KEY` | Backend | Integration | Server-side only; never prefix with `NEXT_PUBLIC_`. |

---

## 5. Database Migration Strategy (Alembic)
KrishiJal ships with Alembic configured in `backend/alembic.ini` and `backend/alembic/env.py`:
- **Baseline revision:** `0001_krishijal_baseline` idempotently ensures all Stage 3–18 tables, incremental columns, and indexes exist without dropping or resetting existing farmer records.
- **Check current revision:** `cd backend && alembic current`
- **Apply pending migrations safely:** `cd backend && alembic upgrade head`
- **Create a new schema migration:** `cd backend && alembic revision --autogenerate -m "describe_change"` (always review generated SQL before committing; never run destructive `drop_table` migrations automatically in CI).

---

## 6. Backup & Recovery Guide
- **Linux / macOS / CI:** `./backend/scripts/backup_postgres.sh` (reads `$DATABASE_URL`, writes custom-format compressed dump `./backups/krishijal_<timestamp>.dump`).
- **Windows PowerShell:** `.\backend\scripts\backup_postgres.ps1`
- **Restore onto a clean PostgreSQL database:**
  ```bash
  pg_restore --clean --if-exists --no-owner --no-acl --dbname="$DATABASE_URL" ./backups/krishijal_TIMESTAMP.dump
  alembic upgrade head
  ```

---

## 7. CI/CD Workflows (GitHub Actions)
- **Pull Request CI (`.github/workflows/ci-pr.yml`):** Runs with `contents: read`, executes `npx tsc --noEmit`, `npm run build`, PostgreSQL `alembic upgrade head`, Stage 3–19 `pytest`, `docker compose config`, and validates Docker builds without pushing.
- **Main Branch CD (`.github/workflows/cd-main.yml`):** Runs all verification checks, builds and publishes `:latest` and `:<sha>` images to `ghcr.io`, and runs the guarded `deploy-production` job **only** when repository variable `DEPLOY_TARGET_ENABLED=true` and environment `production` secrets/vars are configured.

---

## 8. Cloud Hosting Evaluation & Recommendation

| Component | Recommended Host | Why | Free-Tier / Cost Notes |
|---|---|---|---|
| **Frontend (Next.js 14)** | **Vercel** | Native Next.js App Router, global HTTPS edge CDN, automatic PR previews, PWA asset headers (`/sw.js`). | Hobby free tier for non-commercial/demo; Pro ~$20/mo. **Cannot host the persistent FastAPI background worker.** |
| **Backend + Worker (FastAPI)** | **Render Web Service / Railway / Fly.io** | Runs persistent `backend/Dockerfile` (`--workers 1`) with HTTPS, reverse proxy headers, persistent disk for `/app/app/ml/saved_models` & `/app/data`, and uninterrupted 60s `alert_monitor` cycles. | Free web tiers often sleep after 15m inactivity (pausing background alerts & Wokwi/Telegram webhooks). Always-on starter containers cost ~$7/mo (Render Starter / Railway). |
| **PostgreSQL 16** | **Neon / Supabase / Render Managed Postgres** | Standard managed PostgreSQL with SSL, automated snapshots, and connection pooling. | Free tiers hold 0.5 GB storage; production starter DB ~$7–$19/mo. |
| **Ollama LLM (Optional)** | Self-hosted VM / Sarvam Primary | Large RAM (4–8 GB+) required for `llama3.2:3b`. Rely on **Sarvam AI** (`SARVAM_API_KEY`) in lightweight cloud deployments and reserve Ollama for a GPU/CPU VM (`OLLAMA_BASE_URL`). | Sarvam API pay-per-use; dedicated Ollama VM ~$20–$40/mo. |

### External Service Checklist (Requires Public HTTPS)
1. **Telegram Bot Webhook:** Set `TELEGRAM_WEBHOOK_URL=https://api.your-domain.example/api/notifications/telegram/webhook` and call `/api/notifications/telegram/set-webhook` after HTTPS backend is live.
2. **Web Push (VAPID):** Browsers allow `localhost` in dev, but require HTTPS in production. Ensure `FRONTEND_APP_URL` uses `https://`.
3. **Resend Email:** Verify sender domain DNS (`SPF`/`DKIM`) in Resend before using `RESEND_FROM_EMAIL` for arbitrary farmer emails.
4. **ESP32 / Wokwi Telemetry & Valve Control:** Update `API_BASE_URL` in `iot_simulation/wokwi/include/config.h` to the deployed `BACKEND_PUBLIC_URL`.

---

## 9. Troubleshooting
- **Production startup exits immediately (`JWT_SECRET_KEY` or `DATABASE_URL`):** Verify `ENVIRONMENT=production` has a unique >=24-char `JWT_SECRET_KEY`, valid `postgresql://` `DATABASE_URL`, and non-wildcard `CORS_ALLOWED_ORIGINS`.
- **Docker build OOM or slow PyTorch install:** `backend/Dockerfile` already uses PyTorch's CPU wheel index (`download.pytorch.org/whl/cpu`). Ensure BuildKit is enabled (`DOCKER_BUILDKIT=1`).
- **CORS blocked in browser:** Add exact frontend origin (including `https://`, no trailing slash) to `CORS_ALLOWED_ORIGINS`.
- **Duplicate alerts or notifications:** Confirm Uvicorn runs with `--workers 1`, or set `ALERT_MONITOR_ENABLED=false` on extra replicas.
- **Hindi/Kannada glyphs missing in Linux PDF:** `backend/Dockerfile` installs `fonts-noto-core` and `fonts-dejavu-core`; verify `/usr/share/fonts/truetype/noto/` exists inside the container.
