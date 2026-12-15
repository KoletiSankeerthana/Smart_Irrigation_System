import logging
import time
from typing import Any, Dict
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.orm import sessionmaker, declarative_base
from app.config import settings

logger = logging.getLogger("krishijal.database")

Base = declarative_base()


def init_engine(target_url: str | None = None, allow_sqlite_fallback: bool | None = None):
    """Initializes SQLAlchemy engine with production pooling; refuses SQLite fallback in strict production mode."""
    db_url = target_url if target_url is not None else settings.DATABASE_URL
    allow_fallback = (
        settings.ALLOW_SQLITE_FALLBACK if allow_sqlite_fallback is None else allow_sqlite_fallback
    )
    try:
        is_pg = db_url.startswith("postgresql")
        kwargs: Dict[str, Any] = {"pool_pre_ping": True}
        if is_pg:
            kwargs.update({
                "connect_args": {"connect_timeout": 5},
                "pool_size": settings.DB_POOL_SIZE,
                "max_overflow": settings.DB_MAX_OVERFLOW,
                "pool_timeout": settings.DB_POOL_TIMEOUT,
                "pool_recycle": settings.DB_POOL_RECYCLE,
            })
        else:
            kwargs["connect_args"] = {"check_same_thread": False}

        eng = create_engine(db_url, **kwargs)
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("Database engine initialized successfully (%s).", "postgresql" if is_pg else "sqlite")
        return eng
    except Exception as e:
        if settings.is_production or not allow_fallback:
            raise RuntimeError(
                f"Critical database initialization error: PostgreSQL connection failed ({type(e).__name__}). "
                "SQLite fallback is disabled in production."
            ) from e
        logger.warning(f"PostgreSQL connection failed ({e}). Falling back to local SQLite for development.")
        return create_engine(
            "sqlite:///./krishijal_demo.db",
            connect_args={"check_same_thread": False},
        )


engine = init_engine()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """FastAPI dependency that yields a SQLAlchemy database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_database_health() -> Dict[str, Any]:
    """Verify database connectivity and table readiness without exposing credentials."""
    t0 = time.perf_counter()
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        tables = inspect(engine).get_table_names()
        return {
            "connected": True,
            "dialect": engine.dialect.name,
            "latency_ms": latency_ms,
            "tables_count": len(tables),
        }
    except Exception as exc:
        return {
            "connected": False,
            "dialect": engine.dialect.name if engine else "unknown",
            "error": type(exc).__name__,
        }


