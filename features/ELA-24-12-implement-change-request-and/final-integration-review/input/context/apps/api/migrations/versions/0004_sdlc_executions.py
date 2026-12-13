"""SDLC execution: one execution record per venture and the run poll time

Revision ID: 0004_sdlc_executions
Revises: 0003_artifact_versions
Create Date: 2026-12-12
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_sdlc_executions"
down_revision: str | Sequence[str] | None = "0003_artifact_versions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PHASES = (
    "provisioning",
    "planning",
    "linking",
    "reviewing",
    "verifying",
    "completed",
    "paused",
    "failed",
)


def upgrade() -> None:
    op.add_column("runs", sa.Column("next_poll_at", sa.DateTime(timezone=True), nullable=True))
    allowed = ", ".join(f"'{phase}'" for phase in PHASES)
    op.create_table(
        "sdlc_executions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("venture_id", sa.Uuid(), nullable=False),
        sa.Column("stage_id", sa.Uuid(), nullable=False),
        sa.Column("feature_id", sa.String(32), nullable=False),
        sa.Column("service_repo", sa.String(200), nullable=False),
        sa.Column("sprint_repo", sa.String(200), nullable=False),
        sa.Column("workspace_dir", sa.String(2000), nullable=False),
        sa.Column("phase", sa.String(16), nullable=False),
        sa.Column("session_id", sa.Uuid(), nullable=True),
        sa.Column("process_group_id", sa.Integer(), nullable=True),
        sa.Column("process_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("launch_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("review_index", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("pr_urls", postgresql.JSONB(), nullable=False),
        sa.Column("linear_issues", postgresql.JSONB(), nullable=True),
        sa.Column("base_shas", postgresql.JSONB(), nullable=False),
        sa.Column("plugin_state", postgresql.JSONB(), nullable=False),
        sa.Column("error_code", sa.String(100), nullable=True),
        sa.Column("error_message", sa.String(500), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sdlc_executions")),
        sa.ForeignKeyConstraint(
            ["venture_id"],
            ["ventures.id"],
            name=op.f("fk_sdlc_executions_venture_id_ventures"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["stage_id"],
            ["stages.id"],
            name=op.f("fk_sdlc_executions_stage_id_stages"),
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("venture_id", name=op.f("uq_sdlc_executions_venture_id")),
        sa.CheckConstraint(f"phase IN ({allowed})", name=op.f("ck_sdlc_executions_phase")),
    )
    op.create_index(op.f("ix_sdlc_executions_stage_id"), "sdlc_executions", ["stage_id"])


def downgrade() -> None:
    op.drop_table("sdlc_executions")
    op.drop_column("runs", "next_poll_at")
