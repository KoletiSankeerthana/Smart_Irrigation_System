"""Pytest session fixture ensuring PostgreSQL schema & incremental column migrations exist before tests run."""
import pytest
from app.main import ensure_database_schema


@pytest.fixture(scope="session", autouse=True)
def apply_schema_migrations():
    ensure_database_schema()
