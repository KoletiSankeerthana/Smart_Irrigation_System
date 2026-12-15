import os
import sys

# Ensure backend venv site-packages are automatically discovered on sys.path
_CUR_DIR = os.path.dirname(os.path.abspath(__file__))
_BACKEND_DIR = os.path.dirname(_CUR_DIR)
_VENV_PACKAGES = os.path.join(_BACKEND_DIR, "venv", "Lib", "site-packages")
if os.path.isdir(_VENV_PACKAGES) and _VENV_PACKAGES not in sys.path:
    sys.path.insert(0, _VENV_PACKAGES)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from contextlib import asynccontextmanager
import logging
import time
import uuid
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import engine, Base, check_database_health
from app.utils.logging_config import configure_logging, set_request_id, reset_request_id

configure_logging(log_level=settings.LOG_LEVEL, log_format=settings.LOG_FORMAT)
_app_logger = logging.getLogger("krishijal.api")
from app.models import farmer, field, sensor, weather, chat, irrigation, alert, notification  # noqa: F401
from app.routes import (
    auth_routes,
    farmer_routes,
    field_routes,
    sensor_routes,
    weather_routes,
    ml_routes,
    ai_routes,
    irrigation_routes,
    alert_routes,
    notification_routes,
    report_routes,
    iot_routes,
)


def ensure_database_schema(bind_conn=None):
    """Ensure all database tables, incremental columns, and indexes exist idempotently."""
    target = bind_conn if bind_conn is not None else engine
    Base.metadata.create_all(bind=target)
    from contextlib import nullcontext
    from sqlalchemy import inspect, text
    inspector = inspect(target)
    dialect_name = target.dialect.name
    ts_type = "TIMESTAMP WITH TIME ZONE" if dialect_name == "postgresql" else "DATETIME"
    bool_false = "BOOLEAN NOT NULL DEFAULT FALSE" if dialect_name == "postgresql" else "BOOLEAN NOT NULL DEFAULT 0"
    bool_true = "BOOLEAN NOT NULL DEFAULT TRUE" if dialect_name == "postgresql" else "BOOLEAN NOT NULL DEFAULT 1"
    int_zero = "INTEGER NOT NULL DEFAULT 0"
    int_one = "INTEGER NOT NULL DEFAULT 1"
    column_migrations = {
        "farmers": [
            ("latitude", "FLOAT"),
            ("longitude", "FLOAT"),
            ("email_notifications_enabled", bool_true),
            ("sms_notifications_enabled", bool_false),
            ("mobile_verified", bool_false),
            ("mobile_verified_at", ts_type),
            ("otp_last_sent_at", ts_type),
            ("otp_window_started_at", ts_type),
            ("otp_resend_count", int_zero),
            ("otp_verify_attempts", int_zero),
            ("telegram_chat_id", "VARCHAR(64)"),
            ("telegram_username", "VARCHAR(100)"),
            ("telegram_notifications_enabled", bool_false),
            ("telegram_linked_at", ts_type),
            ("telegram_category_prefs_json", "VARCHAR(1000)"),
        ],
        "notification_deliveries": [
            ("notification_type", "VARCHAR(64)"),
            ("event_ref", "VARCHAR(96)"),
            ("attempt_count", int_one),
            ("provider_message_sid", "VARCHAR(64)"),
            ("provider_error_code", "VARCHAR(32)"),
            ("last_attempt_at", ts_type),
            ("updated_at", ts_type),
        ],
        "fields": [
            ("latitude", "FLOAT"),
            ("longitude", "FLOAT"),
            ("gps_latitude", "FLOAT"),
            ("gps_longitude", "FLOAT"),
            ("moisture_threshold_min", "FLOAT"),
            ("moisture_threshold_max", "FLOAT"),
            ("automation_enabled", "BOOLEAN NOT NULL DEFAULT FALSE"),
            ("max_irrigation_duration_minutes", "INTEGER NOT NULL DEFAULT 60"),
            ("max_water_volume_liters", "FLOAT"),
        ],
        "sensors": [
            ("device_name", "VARCHAR(150)"),
            ("device_source", "VARCHAR(32) NOT NULL DEFAULT 'physical'"),
            ("device_key_hash", "VARCHAR(128)"),
            ("device_key_prefix", "VARCHAR(16)"),
            ("valve_state", "VARCHAR(24) NOT NULL DEFAULT 'OFF'"),
            ("valve_gpio_pin", "INTEGER"),
            ("last_valve_state_at", ts_type),
            ("updated_at", ts_type),
        ],
        "sensor_readings": [
            ("humidity", "FLOAT"),
            ("source", "VARCHAR(32)"),
        ],
        "weather_data": [
            ("feels_like", "FLOAT"),
            ("temp_min", "FLOAT"),
            ("temp_max", "FLOAT"),
            ("expected_precipitation_mm", "FLOAT DEFAULT 0.0"),
            ("weather_icon", "VARCHAR(50)"),
            ("et0_mm", "FLOAT"),
            ("latitude", "FLOAT"),
            ("longitude", "FLOAT"),
            ("sunrise", "VARCHAR(64)"),
            ("sunset", "VARCHAR(64)"),
        ],
        "monitor_farmer_cycles": [
            ("emails_sent", int_zero),
            ("emails_failed", int_zero),
            ("emails_skipped", int_zero),
            ("telegram_sent", int_zero),
            ("telegram_failed", int_zero),
            ("telegram_skipped", int_zero),
        ],
    }
    cm = nullcontext(bind_conn) if bind_conn is not None else engine.begin()
    with cm as conn:
        for table_name, cols in column_migrations.items():
            if inspector.has_table(table_name):
                existing = {c["name"] for c in inspector.get_columns(table_name)}
                for col_name, col_type in cols:
                    if col_name not in existing:
                        conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_type}"))
        if inspector.has_table("irrigation_history"):
            if dialect_name == "postgresql":
                conn.execute(text("ALTER TABLE irrigation_history ALTER COLUMN water_volume_liters DROP NOT NULL"))
                conn.execute(text("ALTER TABLE irrigation_history ALTER COLUMN water_volume_liters DROP DEFAULT"))
            elif dialect_name == "sqlite":
                cols_info = inspector.get_columns("irrigation_history")
                wv_col = next((c for c in cols_info if c["name"] == "water_volume_liters"), None)
                if wv_col and not wv_col.get("nullable", True):
                    for idx_info in inspector.get_indexes("irrigation_history"):
                        idx_name = idx_info.get("name")
                        if idx_name:
                            conn.execute(text(f"DROP INDEX IF EXISTS {idx_name}"))
                    conn.execute(text("ALTER TABLE irrigation_history RENAME TO _irrigation_history_mig"))
                    Base.metadata.tables["irrigation_history"].create(bind=conn)
                    col_names = ", ".join(c["name"] for c in cols_info)
                    conn.execute(text(f"INSERT INTO irrigation_history ({col_names}) SELECT {col_names} FROM _irrigation_history_mig"))
                    conn.execute(text("DROP TABLE _irrigation_history_mig"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_irrigation_history_farmer_time ON irrigation_history (farmer_id, started_at)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_irrigation_history_field_time ON irrigation_history (field_id, started_at)"))
        if inspector.has_table("alerts"):
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_alerts_farmer_status ON alerts (farmer_id, status)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_alerts_field_type_status ON alerts (field_id, alert_type, status)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_alerts_created_at ON alerts (created_at)"))
        if inspector.has_table("push_subscriptions"):
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_push_subscriptions_farmer_active ON push_subscriptions (farmer_id, is_active)"))
        if inspector.has_table("notification_deliveries"):
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_notification_deliveries_dedup ON notification_deliveries (alert_id, channel, subscription_id)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_notification_deliveries_alert_channel_farmer ON notification_deliveries (alert_id, channel, farmer_id)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_notification_deliveries_event_channel_farmer ON notification_deliveries (event_ref, channel, farmer_id)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_notification_deliveries_provider_sid ON notification_deliveries (provider_message_sid)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_notification_deliveries_farmer_created ON notification_deliveries (farmer_id, created_at)"))
        if inspector.has_table("monitor_cycle_runs"):
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_monitor_cycle_runs_started_at ON monitor_cycle_runs (started_at)"))
        if inspector.has_table("monitor_farmer_cycles"):
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_monitor_farmer_cycles_farmer_time ON monitor_farmer_cycles (farmer_id, started_at)"))
        if inspector.has_table("irrigation_schedules"):
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_irrigation_schedules_farmer_status ON irrigation_schedules (farmer_id, status)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_irrigation_schedules_field_date ON irrigation_schedules (field_id, scheduled_date)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_irrigation_schedules_farmer_created ON irrigation_schedules (farmer_id, created_at)"))
        if inspector.has_table("valve_commands"):
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_valve_commands_farmer_created ON valve_commands (farmer_id, created_at)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_valve_commands_field_status ON valve_commands (field_id, status)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_valve_commands_device_status ON valve_commands (device_id, status)"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_valve_commands_idempotency ON valve_commands (idempotency_key)"))
        if inspector.has_table("telegram_link_tokens"):
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_telegram_link_tokens_farmer_expires ON telegram_link_tokens (farmer_id, expires_at)"))


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Fail fast in production if mandatory secrets or production constraints are missing
    settings.validate_production_config()

    # Ensure database tables and incremental columns exist on startup (can be disabled when external migrations manage schema)
    try:
        if settings.RUN_SCHEMA_INIT_ON_STARTUP:
            ensure_database_schema()

        from app.database import SessionLocal
        from app.models.farmer import Farmer
        from app.models.field import Field
        from app.models.sensor import SensorReading
        from app.models.weather import WeatherData
        from datetime import datetime, timezone

        with SessionLocal() as db:
            if not db.query(Farmer).first():
                f = Farmer(
                    farmer_id="frm-001",
                    farmer_name="Rajesh Kumar",
                    email="demo.farmer@example.com",
                    mobile_number="9876543210",
                    state="Karnataka",
                    district="Dharwad",
                    village="Navalgund",
                    preferred_language="en",
                )
                db.add(f)
                f1 = Field(
                    field_id="fld-001",
                    farmer_id="frm-001",
                    field_name="Field 1 - Rice (Paddy)",
                    crop_type="Rice",
                    crop_variety="Basmati 1121",
                    growth_stage="Vegetative",
                    area_acres=3.5,
                    soil_type="Clay",
                    irrigation_type="Flood / Furrow",
                )
                f2 = Field(
                    field_id="fld-002",
                    farmer_id="frm-001",
                    field_name="Field 2 - Cotton",
                    crop_type="Cotton",
                    crop_variety="Bt Cotton",
                    growth_stage="Flowering",
                    area_acres=2.5,
                    soil_type="Black Soil",
                    irrigation_type="Drip",
                )
                db.add_all([f1, f2])
                db.commit()

                sr1 = SensorReading(
                    field_id="fld-001",
                    sensor_id="sns-001",
                    soil_moisture=72.0,
                    soil_temperature=26.5,
                    soil_ph=6.8,
                    battery_level=94.0,
                    reading_timestamp=datetime.now(timezone.utc),
                )
                sr2 = SensorReading(
                    field_id="fld-002",
                    sensor_id="sns-002",
                    soil_moisture=34.0,
                    soil_temperature=28.0,
                    soil_ph=7.1,
                    battery_level=88.0,
                    reading_timestamp=datetime.now(timezone.utc),
                )
                w1 = WeatherData(
                    field_id="fld-001",
                    temperature=29.5,
                    humidity=58.0,
                    rainfall_probability=20.0,
                    wind_speed=8.5,
                    weather_condition="Partly Cloudy",
                    forecast_timestamp=datetime.now(timezone.utc),
                )
                db.add_all([sr1, sr2, w1])
                db.commit()
    except Exception as e:
        print(f"Startup DB init notice: {e}")

    # Preload ML pipelines and validate saved artifacts on backend startup
    try:
        from app.ml.predict import preload_models
        preload_models()
    except Exception as ml_err:
        print(f"Startup ML model preload notice: {ml_err}")

    # Validate Resend email configuration safely without exposing credentials
    try:
        from app.services.email_service import validate_resend_config
        email_ok, email_issue = validate_resend_config()
        if email_ok:
            print("Resend email notifications validated and enabled.")
        else:
            print(f"Resend email notifications disabled: {email_issue}")
    except Exception as email_err:
        print(f"Resend config check notice: {type(email_err).__name__}")

    # Start automatic background alert monitoring worker (reuses Stage 7 alert engine + Web Push)
    try:
        from app.services.alert_monitor import start_alert_monitor, stop_alert_monitor
        start_alert_monitor()
    except Exception as mon_err:
        print(f"Background alert monitor startup notice: {mon_err}")

    try:
        yield
    finally:
        try:
            from app.services.alert_monitor import stop_alert_monitor
            stop_alert_monitor(timeout=5.0)
        except Exception as stop_err:
            print(f"Background alert monitor shutdown notice: {stop_err}")


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description=(
        "Backend REST API for KrishiJal – AI-Powered Smart Irrigation System. "
        "Handles farmer & field registration, IoT sensor data ingestion & validation, "
        "PostgreSQL historical storage, and weather forecast integration."
    ),
    lifespan=lifespan,
)

# Configure CORS for Next.js frontend integration
# In development/test, allow local localhost/127.0.0.1 ports; in production, enforce explicit CORS_ALLOWED_ORIGINS only.
cors_kwargs = {
    "allow_origins": settings.cors_origins_list,
    "allow_credentials": True,
    "allow_methods": ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    "allow_headers": ["*"],
    "expose_headers": ["Content-Disposition", "X-Report-Type", "X-Request-ID"],
}
if not settings.is_production:
    cors_kwargs["allow_origin_regex"] = r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"

app.add_middleware(CORSMiddleware, **cors_kwargs)


@app.middleware("http")
async def request_correlation_logging_middleware(request: Request, call_next):
    incoming_rid = request.headers.get("X-Request-ID", "").strip()
    rid = incoming_rid[:64] if incoming_rid else f"req-{uuid.uuid4().hex[:12]}"
    token = set_request_id(rid)
    t0 = time.perf_counter()
    try:
        response: Response = await call_next(request)
        duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        response.headers["X-Request-ID"] = rid
        _app_logger.info(
            "http_request method=%s path=%s status=%s duration_ms=%s",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )
        return response
    except Exception as exc:
        duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        _app_logger.error(
            "http_request_error method=%s path=%s error=%s duration_ms=%s",
            request.method,
            request.url.path,
            type(exc).__name__,
            duration_ms,
        )
        raise
    finally:
        reset_request_id(token)

# Include API Routers
app.include_router(auth_routes.router)
app.include_router(farmer_routes.router)
app.include_router(field_routes.router)
app.include_router(sensor_routes.router)
app.include_router(weather_routes.router)
app.include_router(ml_routes.router)
app.include_router(ai_routes.router)
app.include_router(irrigation_routes.router)
app.include_router(irrigation_routes.analytics_router)
app.include_router(alert_routes.router)
app.include_router(notification_routes.router)
app.include_router(report_routes.router)
app.include_router(iot_routes.router)


@app.get("/", tags=["Health"])
def root():
    return {
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "status": "running",
        "docs_url": "/docs",
    }


def _build_operational_health() -> dict:
    from app.services.alert_monitor import get_alert_monitor_status
    from app.services.email_service import validate_resend_config
    from app.services.telegram_service import validate_telegram_config
    from app.ml.predict import _PIPELINE, _VOLUME_PIPELINE, _MODEL_LOAD_ERRORS

    db_health = check_database_health()
    email_ok, email_issue = validate_resend_config()
    tg_ok, tg_issue = validate_telegram_config()
    vapid_ok = bool((settings.VAPID_PUBLIC_KEY or "").strip() and (settings.VAPID_PRIVATE_KEY or "").strip())
    monitor_st = get_alert_monitor_status()

    overall_healthy = bool(db_health.get("connected"))
    return {
        "status": "healthy" if overall_healthy else "degraded",
        "environment": settings.ENVIRONMENT,
        "database": "postgresql" if db_health.get("dialect") == "postgresql" else db_health.get("dialect"),
        "database_health": db_health,
        "alert_monitor": monitor_st,
        "integrations": {
            "telegram": {"configured": bool(tg_ok), "reason": None if tg_ok else tg_issue},
            "resend_email": {"configured": bool(email_ok), "reason": None if email_ok else email_issue},
            "web_push_vapid": {"configured": vapid_ok},
            "sarvam_ai": {"configured": bool((settings.SARVAM_API_KEY or "").strip())},
            "ollama": {"configured": bool((settings.OLLAMA_BASE_URL or "").strip()), "model": settings.OLLAMA_MODEL},
        },
        "ml_inference": {
            "classifier_loaded": _PIPELINE is not None,
            "volume_regressor_loaded": _VOLUME_PIPELINE is not None,
            "has_load_errors": bool(_MODEL_LOAD_ERRORS),
        },
    }


@app.get("/health", tags=["Health"])
def health_check(response: Response):
    payload = _build_operational_health()
    if payload["status"] != "healthy":
        response.status_code = 503
    return payload


@app.get("/api/system/health", tags=["Health"])
def system_operational_health(response: Response):
    """Sanitized operational readiness endpoint across DB, worker, ML, and external integrations."""
    payload = _build_operational_health()
    if payload["status"] != "healthy":
        response.status_code = 503
    return payload

