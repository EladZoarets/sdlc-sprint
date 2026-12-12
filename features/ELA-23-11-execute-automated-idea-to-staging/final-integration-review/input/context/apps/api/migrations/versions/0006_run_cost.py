"""Model cost per run

Revision ID: 0006_run_cost
Revises: 0005_staging_deployments
Create Date: 2026-12-12
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_run_cost"
down_revision: str | Sequence[str] | None = "0005_staging_deployments"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("runs", sa.Column("cost_usd", sa.Numeric(12, 6), nullable=True))


def downgrade() -> None:
    op.drop_column("runs", "cost_usd")
