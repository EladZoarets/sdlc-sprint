"""Initial venture schema

Revision ID: 0001_initial_venture_schema
Revises:
Create Date: 2026-11-28
"""

from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial_venture_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def entity_columns() -> list[sa.Column[Any]]:
    return [
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    ]


def parent_constraint(table: str, column: str, parent: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        [column],
        [f"{parent}.id"],
        name=op.f(f"fk_{table}_{column}_{parent}"),
        ondelete="CASCADE",
    )


def one_of(table: str, column: str, *values: str) -> sa.CheckConstraint:
    allowed = ", ".join(f"'{value}'" for value in values)
    return sa.CheckConstraint(f"{column} IN ({allowed})", name=op.f(f"ck_{table}_{column}"))


def upgrade() -> None:
    op.create_table(
        "ventures",
        *entity_columns(),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ventures")),
    )
    op.create_index("ix_ventures_created_at_id", "ventures", ["created_at", "id"])

    op.create_table(
        "stages",
        *entity_columns(),
        sa.Column("venture_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_stages")),
        parent_constraint("stages", "venture_id", "ventures"),
        sa.UniqueConstraint("venture_id", "kind", name=op.f("uq_stages_venture_id_kind")),
        one_of(
            "stages",
            "kind",
            "research",
            "prd",
            "architecture",
            "sdlc_run",
            "staging",
            "change_request",
        ),
        one_of(
            "stages",
            "status",
            "pending",
            "in_progress",
            "awaiting_approval",
            "approved",
            "rejected",
            "failed",
            "cancelled",
        ),
    )

    op.create_table(
        "artifacts",
        *entity_columns(),
        sa.Column("stage_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(50), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("uri", sa.String(2000), nullable=True),
        sa.Column("content", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_artifacts")),
        parent_constraint("artifacts", "stage_id", "stages"),
    )
    op.create_index(op.f("ix_artifacts_stage_id"), "artifacts", ["stage_id"])

    op.create_table(
        "approvals",
        *entity_columns(),
        sa.Column("stage_id", sa.Uuid(), nullable=False),
        sa.Column("decision", sa.String(16), nullable=False),
        sa.Column("decided_by", sa.String(200), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_approvals")),
        parent_constraint("approvals", "stage_id", "stages"),
        one_of("approvals", "decision", "approved", "rejected"),
    )
    op.create_index(op.f("ix_approvals_stage_id"), "approvals", ["stage_id"])

    op.create_table(
        "runs",
        *entity_columns(),
        sa.Column("stage_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_runs")),
        parent_constraint("runs", "stage_id", "stages"),
        one_of("runs", "status", "queued", "running", "succeeded", "failed", "cancelled"),
    )
    op.create_index(op.f("ix_runs_stage_id"), "runs", ["stage_id"])


def downgrade() -> None:
    for table in ("runs", "approvals", "artifacts", "stages", "ventures"):
        op.drop_table(table)
