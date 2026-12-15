# KrishiJal Backend Production Dockerfile (Python 3.12 + FastAPI + ML + PDF + Background Monitor)
FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt .
RUN python -m pip install --upgrade pip \
    && pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt

FROM python:3.12-slim AS runner

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ENVIRONMENT=production \
    BACKEND_HOST=0.0.0.0 \
    BACKEND_PORT=8000 \
    MPLCONFIGDIR=/tmp/matplotlib

WORKDIR /app

# Runtime libs: PostgreSQL client libpq, curl for healthchecks, and Unicode fonts for EN/HI/KN PDF export
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    fonts-dejavu-core \
    fonts-noto-core \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

COPY backend/alembic.ini ./
COPY backend/alembic ./alembic
COPY backend/app ./app
COPY backend/data ./data
COPY backend/scripts ./scripts

RUN chmod +x /app/scripts/docker_entrypoint.sh \
    && groupadd --system --gid 1001 appgroup \
    && useradd --system --uid 1001 --gid appgroup appuser \
    && mkdir -p /app/data/mlflow_artifacts /app/app/ml/saved_models /app/backups \
    && chown -R appuser:appgroup /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=8s --start-period=25s --retries=3 \
  CMD curl -fsS "http://127.0.0.1:${PORT:-${BACKEND_PORT:-8000}}/health" || exit 1

CMD ["/app/scripts/docker_entrypoint.sh"]
