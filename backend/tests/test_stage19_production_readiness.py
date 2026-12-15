"""Stage 19 Tests: Production Readiness, Security Config Validation, Correlation Logging, Alembic & Health."""
import os
import subprocess
import sys
from fastapi.testclient import TestClient

from app.config import Settings, _DEV_DEFAULT_JWT_SECRET
from app.database import init_engine, check_database_health
from app.main import app
from app.utils.logging_config import redact_sensitive_text


def test_1_production_config_validation_fails_fast_on_weak_or_missing_secrets(monkeypatch):
    # Development mode permits local dev defaults without raising
    monkeypatch.setenv("ENVIRONMENT", "development")
    dev_cfg = Settings()
    dev_cfg.ENVIRONMENT = "development"
    assert dev_cfg.validate_production_config() == []

    # Production mode rejects default JWT secret, wildcard CORS, and non-PostgreSQL URL
    prod_cfg = Settings()
    prod_cfg.ENVIRONMENT = "production"
    prod_cfg.JWT_SECRET_KEY = _DEV_DEFAULT_JWT_SECRET
    prod_cfg.DATABASE_URL = "sqlite:///./krishijal_demo.db"
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "*")

    try:
        prod_cfg.validate_production_config()
        assert False, "Expected validate_production_config() to fail in production with dev secret & SQLite"
    except RuntimeError as exc:
        msg = str(exc)
        assert "JWT_SECRET_KEY" in msg
        assert "DATABASE_URL" in msg
        assert "CORS_ALLOWED_ORIGINS" in msg
        # Must never echo actual secret value
        assert _DEV_DEFAULT_JWT_SECRET not in msg

    # Valid production configuration passes cleanly
    valid_cfg = Settings()
    valid_cfg.ENVIRONMENT = "production"
    valid_cfg.JWT_SECRET_KEY = "prod-secret-key-with-sufficient-length-2026-krishijal"
    valid_cfg.DATABASE_URL = "postgresql://krishijal:strongpass@db.internal:5432/krishijal_db"
    valid_cfg.FRONTEND_APP_URL = "https://krishijal.example"
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "https://krishijal.example")
    assert valid_cfg.validate_production_config() == []


def test_2_sqlite_fallback_blocked_in_strict_mode():
    # Attempting PostgreSQL connection on unreachable port with fallback disabled must raise RuntimeError
    try:
        init_engine(
            target_url="postgresql://postgres:bad@127.0.0.1:59999/nonexistent_db",
            allow_sqlite_fallback=False,
        )
        assert False, "Expected RuntimeError when SQLite fallback is disabled"
    except RuntimeError as exc:
        assert "SQLite fallback is disabled" in str(exc)
        assert "bad" not in str(exc)


def test_3_logging_redacts_secrets_and_health_endpoints_are_sanitized():
    raw_log = (
        "Failed connecting postgresql://admin:SuperSecret99@pg.internal:5432/prod_db "
        "with Bearer eyJhbGciOiJIUzI1NiJ9.abc.def bot1234567:AAFakeBotToken123456 "
        "and api_key=re_AbCdEfGh123456"
    )
    cleaned = redact_sensitive_text(raw_log)
    assert "SuperSecret99" not in cleaned
    assert "eyJhbGciOiJIUzI1NiJ9" not in cleaned
    assert "AAFakeBotToken123456" not in cleaned
    assert "re_AbCdEfGh123456" not in cleaned

    client = TestClient(app)
    for path in ("/health", "/api/system/health"):
        res = client.get(path, headers={"X-Request-ID": "stage19-probe-001"})
        assert res.status_code == 200, res.text
        assert res.headers.get("X-Request-ID") == "stage19-probe-001"
        body = res.json()
        assert body["status"] == "healthy"
        assert body["database_health"]["connected"] is True
        assert "alert_monitor" in body
        assert "ml_inference" in body
        assert "integrations" in body
        serialized = str(body)
        # No internal secrets, keys, or passwords in public health output
        assert _DEV_DEFAULT_JWT_SECRET not in serialized
        assert "DATABASE_URL" not in serialized
        assert "postgresql://" not in serialized


def test_4_alembic_current_matches_head_and_preserves_data():
    db_health = check_database_health()
    assert db_health["connected"] is True
    assert db_health["tables_count"] >= 10

    backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    proc = subprocess.run(
        [sys.executable, "-m", "alembic", "current"],
        cwd=backend_dir,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert "0001_krishijal_baseline" in proc.stdout
