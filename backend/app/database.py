import logging
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from app.config import settings

logger = logging.getLogger("krishijal.database")

Base = declarative_base()


def init_engine():
    """Initializes the database engine, falling back to local SQLite if PostgreSQL is unreachable."""
    try:
        connect_args = {"connect_timeout": 3} if "postgresql" in settings.DATABASE_URL else {}
        eng = create_engine(
            settings.DATABASE_URL,
            pool_pre_ping=True,
            connect_args=connect_args,
        )
        # Test connection with a fast ping
        with eng.connect() as conn:
            pass
        logger.info("Connected to PostgreSQL successfully.")
        return eng
    except Exception as e:
        logger.warning(f"PostgreSQL connection failed ({e}). Falling back to local SQLite so backend remains 100% online.")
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


