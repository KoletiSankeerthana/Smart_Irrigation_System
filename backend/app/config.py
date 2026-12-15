import os
from typing import List
from dotenv import load_dotenv

load_dotenv()

_DEV_DEFAULT_JWT_SECRET = "krishijal-ai-secret-jwt-key-2026-auth-secure"


class Settings:
    PROJECT_NAME: str = "KrishiJal – Smart Irrigation System API"
    VERSION: str = "1.0.0"

    ENVIRONMENT: str = os.getenv("ENVIRONMENT", os.getenv("APP_ENV", "development")).strip().lower()
    BACKEND_PUBLIC_URL: str = os.getenv("BACKEND_PUBLIC_URL", "http://localhost:8000").strip().rstrip("/")
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").strip().upper()
    LOG_FORMAT: str = os.getenv(
        "LOG_FORMAT",
        "json" if os.getenv("ENVIRONMENT", "").strip().lower() == "production" else "text",
    ).strip().lower()

    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql://postgres@localhost:5432/krishijal_db"
    )
    DB_POOL_SIZE: int = int(os.getenv("DB_POOL_SIZE", "10"))
    DB_MAX_OVERFLOW: int = int(os.getenv("DB_MAX_OVERFLOW", "20"))
    DB_POOL_TIMEOUT: int = int(os.getenv("DB_POOL_TIMEOUT", "30"))
    DB_POOL_RECYCLE: int = int(os.getenv("DB_POOL_RECYCLE", "1800"))
    ALLOW_SQLITE_FALLBACK: bool = os.getenv(
        "ALLOW_SQLITE_FALLBACK",
        "false" if os.getenv("ENVIRONMENT", "").strip().lower() == "production" else "true",
    ).lower() in ("true", "1", "yes")
    RUN_SCHEMA_INIT_ON_STARTUP: bool = os.getenv("RUN_SCHEMA_INIT_ON_STARTUP", "true").lower() in ("true", "1", "yes")
    TRUST_PROXY_HEADERS: bool = os.getenv("TRUST_PROXY_HEADERS", "true").lower() in ("true", "1", "yes")

    # ML Artifacts & Data Paths (supports persistent volumes in Docker/cloud)
    ML_SAVED_MODELS_DIR: str = os.getenv("ML_SAVED_MODELS_DIR", "")
    ML_DATA_DIR: str = os.getenv("ML_DATA_DIR", "")

    OPENWEATHER_API_KEY: str = os.getenv("OPENWEATHER_API_KEY", "")
    OPENWEATHER_BASE_URL: str = os.getenv(
        "OPENWEATHER_BASE_URL",
        "https://api.openweathermap.org/data/2.5"
    )

    # Security & JWT Authentication
    JWT_SECRET_KEY: str = os.getenv(
        "JWT_SECRET_KEY",
        "krishijal-ai-secret-jwt-key-2026-auth-secure"
    )
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))  # 24 hours

    # LLM & AI Assistant Configuration
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
    OLLAMA_TIMEOUT_SECONDS: float = float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "12.0"))
    AI_FAST_MODE: bool = os.getenv("AI_FAST_MODE", "true").lower() in ("true", "1", "yes")
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")

    # Sarvam AI Multilingual Voice & Chat Configuration (Server-Side Only)
    SARVAM_API_KEY: str = os.getenv("SARVAM_API_KEY", "")
    SARVAM_BASE_URL: str = os.getenv("SARVAM_BASE_URL", "https://api.sarvam.ai")
    SARVAM_STT_MODEL: str = os.getenv("SARVAM_STT_MODEL", "saaras:v4")
    SARVAM_TTS_MODEL: str = os.getenv("SARVAM_TTS_MODEL", "bulbul:v3")
    SARVAM_TTS_SPEAKER: str = os.getenv("SARVAM_TTS_SPEAKER", "shubh")
    SARVAM_CHAT_MODEL: str = os.getenv("SARVAM_CHAT_MODEL", "sarvam-105b-conversations")
    SARVAM_TIMEOUT_SECONDS: float = float(os.getenv("SARVAM_TIMEOUT_SECONDS", "25.0"))
    SARVAM_RATE_LIMIT_PER_MIN: int = int(os.getenv("SARVAM_RATE_LIMIT_PER_MIN", "30"))
    MAX_VOICE_UPLOAD_BYTES: int = int(os.getenv("MAX_VOICE_UPLOAD_BYTES", str(10 * 1024 * 1024)))

    # Web Push / VAPID Configuration (VAPID_PRIVATE_KEY must remain server-side only)
    VAPID_PUBLIC_KEY: str = os.getenv("VAPID_PUBLIC_KEY", "")
    VAPID_PRIVATE_KEY: str = os.getenv("VAPID_PRIVATE_KEY", "")
    VAPID_SUBJECT: str = os.getenv("VAPID_SUBJECT", "mailto:alerts@krishijal.app")

    # Twilio SMS & Verify Configuration (Credentials must remain server-side only)
    TWILIO_ACCOUNT_SID: str = os.getenv("TWILIO_ACCOUNT_SID", "")
    TWILIO_AUTH_TOKEN: str = os.getenv("TWILIO_AUTH_TOKEN", "")
    TWILIO_PHONE_NUMBER: str = os.getenv("TWILIO_PHONE_NUMBER", "")
    TWILIO_VERIFY_SERVICE_SID: str = os.getenv("TWILIO_VERIFY_SERVICE_SID", "")
    TWILIO_STATUS_CALLBACK_URL: str = os.getenv("TWILIO_STATUS_CALLBACK_URL", "")
    TWILIO_TIMEOUT_SECONDS: float = float(os.getenv("TWILIO_TIMEOUT_SECONDS", "10.0"))

    # Resend Email Notification Configuration (API Key must remain server-side only)
    RESEND_API_KEY: str = os.getenv("RESEND_API_KEY", "")
    RESEND_FROM_EMAIL: str = os.getenv("RESEND_FROM_EMAIL", "")
    RESEND_FROM_NAME: str = os.getenv("RESEND_FROM_NAME", "KrishiJal Smart Irrigation")
    RESEND_API_BASE_URL: str = os.getenv("RESEND_API_BASE_URL", "https://api.resend.com")
    RESEND_ALLOW_SIMULATED_ALERTS: bool = os.getenv("RESEND_ALLOW_SIMULATED_ALERTS", "false").lower() in ("true", "1", "yes")
    RESEND_TIMEOUT_SECONDS: float = float(os.getenv("RESEND_TIMEOUT_SECONDS", "10.0"))
    FRONTEND_APP_URL: str = os.getenv("FRONTEND_APP_URL", "http://localhost:3000")

    # Telegram Bot Notifications (Server-Side Secrets Only)
    TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    TELEGRAM_BOT_USERNAME: str = os.getenv("TELEGRAM_BOT_USERNAME", "")
    TELEGRAM_WEBHOOK_SECRET: str = os.getenv("TELEGRAM_WEBHOOK_SECRET", "")
    TELEGRAM_WEBHOOK_URL: str = os.getenv("TELEGRAM_WEBHOOK_URL", "")
    TELEGRAM_API_BASE_URL: str = os.getenv("TELEGRAM_API_BASE_URL", "https://api.telegram.org")
    TELEGRAM_TIMEOUT_SECONDS: float = float(os.getenv("TELEGRAM_TIMEOUT_SECONDS", "10.0"))
    TELEGRAM_LINK_TOKEN_TTL_MINUTES: int = int(os.getenv("TELEGRAM_LINK_TOKEN_TTL_MINUTES", "10"))

    # Validation boundaries
    SOIL_MOISTURE_MIN: float = 0.0
    SOIL_MOISTURE_MAX: float = 100.0
    SOIL_TEMP_MIN_C: float = float(os.getenv("SOIL_TEMP_MIN_C", "-10.0"))
    SOIL_TEMP_MAX_C: float = float(os.getenv("SOIL_TEMP_MAX_C", "70.0"))
    AIR_TEMP_MIN_C: float = float(os.getenv("AIR_TEMP_MIN_C", "-20.0"))
    AIR_TEMP_MAX_C: float = float(os.getenv("AIR_TEMP_MAX_C", "60.0"))
    SOIL_PH_MIN: float = 0.0
    SOIL_PH_MAX: float = 14.0

    # Automatic Background Alert Monitoring Worker
    ALERT_MONITOR_ENABLED: bool = os.getenv("ALERT_MONITOR_ENABLED", "true").lower() in ("true", "1", "yes")
    ALERT_MONITOR_INTERVAL_SECONDS: float = max(0.05, float(os.getenv("ALERT_MONITOR_INTERVAL_SECONDS", "60")))
    ALERT_MONITOR_INITIAL_DELAY_SECONDS: float = max(0.0, float(os.getenv("ALERT_MONITOR_INITIAL_DELAY_SECONDS", "5")))

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT in ("production", "prod")

    @property
    def cors_origins_list(self) -> List[str]:
        origins = os.getenv(
            "CORS_ALLOWED_ORIGINS",
            os.getenv(
                "CORS_ORIGINS",
                "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3001,http://127.0.0.1:3001",
            ),
        )
        return [origin.strip().rstrip("/") for origin in origins.split(",") if origin.strip()]

    def validate_production_config(self) -> List[str]:
        """Validate mandatory secrets and production constraints without ever logging secret values."""
        errors: List[str] = []
        if not self.is_production:
            return errors

        if not self.JWT_SECRET_KEY or self.JWT_SECRET_KEY == _DEV_DEFAULT_JWT_SECRET or len(self.JWT_SECRET_KEY) < 24:
            errors.append("JWT_SECRET_KEY must be set to a strong non-default secret (>= 24 characters) in production.")
        if not self.DATABASE_URL or not self.DATABASE_URL.startswith(("postgresql://", "postgresql+psycopg2://")):
            errors.append("DATABASE_URL must be configured for PostgreSQL in production.")
        if not self.FRONTEND_APP_URL or not self.FRONTEND_APP_URL.startswith(("https://", "http://")):
            errors.append("FRONTEND_APP_URL must be configured in production.")

        cors = self.cors_origins_list
        if not cors or "*" in cors:
            errors.append("CORS_ALLOWED_ORIGINS must specify explicit trusted origins (wildcard '*' is disallowed in production).")

        if errors:
            raise RuntimeError("Production configuration validation failed: " + " | ".join(errors))
        return errors


settings = Settings()

