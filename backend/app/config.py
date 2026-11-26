import os
from typing import List
from dotenv import load_dotenv

load_dotenv()


class Settings:
    PROJECT_NAME: str = "KrishiJal – Smart Irrigation System API"
    VERSION: str = "1.0.0"

    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        "postgresql://postgres@localhost:5432/krishijal_db"
    )

    OPENWEATHER_API_KEY: str = os.getenv("OPENWEATHER_API_KEY", "")
    OPENWEATHER_BASE_URL: str = os.getenv(
        "OPENWEATHER_BASE_URL",
        "https://api.openweathermap.org/data/2.5"
    )

    # Security & JWT Authentication
    JWT_SECRET_KEY: str = os.getenv(
        "JWT_SECRET_KEY",
        "krishijal-springboard-7-ai-secret-jwt-key-2026-auth-secure"
    )
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))  # 24 hours

    # LLM & AI Assistant Configuration
    OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
    OLLAMA_TIMEOUT_SECONDS: float = float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "2.0"))
    AI_FAST_MODE: bool = os.getenv("AI_FAST_MODE", "true").lower() in ("true", "1", "yes")
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")

    # Validation boundaries
    SOIL_MOISTURE_MIN: float = 0.0
    SOIL_MOISTURE_MAX: float = 100.0
    SOIL_TEMP_MIN_C: float = float(os.getenv("SOIL_TEMP_MIN_C", "-10.0"))
    SOIL_TEMP_MAX_C: float = float(os.getenv("SOIL_TEMP_MAX_C", "70.0"))
    AIR_TEMP_MIN_C: float = float(os.getenv("AIR_TEMP_MIN_C", "-20.0"))
    AIR_TEMP_MAX_C: float = float(os.getenv("AIR_TEMP_MAX_C", "60.0"))
    SOIL_PH_MIN: float = 0.0
    SOIL_PH_MAX: float = 14.0

    @property
    def cors_origins_list(self) -> List[str]:
        origins = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
        return [origin.strip() for origin in origins.split(",") if origin.strip()]


settings = Settings()

