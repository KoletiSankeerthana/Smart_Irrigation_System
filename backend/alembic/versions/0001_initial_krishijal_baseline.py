"""Initial idempotent KrishiJal PostgreSQL schema baseline (Stages 3-18).

Revision ID: 0001_krishijal_baseline
Revises:
Create Date: 2026-12-12
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0001_krishijal_baseline"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Safely reconcile all models, incremental columns, and indexes without erasing existing farmer data."""
    bind = op.get_bind()
    from app.database import Base
    from app.models import farmer, field, sensor, weather, chat, irrigation, alert, notification  # noqa: F401
    from app.main import ensure_database_schema

    Base.metadata.create_all(bind=bind)
    ensure_database_schema(bind_conn=bind)


def downgrade() -> None:
    """Baseline downgrade is intentionally non-destructive in production to protect farmer data."""
    pass
