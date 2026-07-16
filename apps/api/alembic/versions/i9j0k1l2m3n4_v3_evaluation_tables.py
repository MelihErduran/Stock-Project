"""v3 portfolio snapshots, evaluations, and jobs

Revision ID: i9j0k1l2m3n4
Revises: h8i9j0k1l2m3
Create Date: 2026-07-16 15:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "i9j0k1l2m3n4"
down_revision: Union[str, Sequence[str], None] = "h8i9j0k1l2m3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "portfolio_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("portfolio_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("snapshot_date", sa.Date(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "evaluated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("phase", sa.String(length=32), nullable=False),
        sa.Column("positions_total", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("positions_done", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_value", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("day_pnl", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("day_pnl_pct", sa.Numeric(precision=9, scale=4), nullable=True),
        sa.Column(
            "total_unrealized_pnl", sa.Numeric(precision=18, scale=2), nullable=True
        ),
        sa.Column(
            "total_unrealized_pct", sa.Numeric(precision=9, scale=4), nullable=True
        ),
        sa.Column("metrics_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "portfolio_agent_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True
        ),
        sa.Column("effective_agent_mode", sa.String(length=32), nullable=True),
        sa.Column("cache_hits", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("cache_misses", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["portfolio_id"],
            ["portfolios.id"],
            name="fk_portfolio_snapshots_portfolio_id_portfolios",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_portfolio_snapshots"),
        sa.UniqueConstraint(
            "portfolio_id",
            "snapshot_date",
            "revision",
            name="uq_portfolio_snapshots_portfolio_date_revision",
        ),
    )
    op.create_index(
        "ix_portfolio_snapshots_portfolio_id",
        "portfolio_snapshots",
        ["portfolio_id"],
        unique=False,
    )
    op.create_index(
        "ix_portfolio_snapshots_portfolio_evaluated_at",
        "portfolio_snapshots",
        ["portfolio_id", "evaluated_at"],
        unique=False,
    )

    op.create_table(
        "position_evaluations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "portfolio_snapshot_id", postgresql.UUID(as_uuid=True), nullable=False
        ),
        sa.Column("position_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("symbol", sa.String(length=16), nullable=False),
        sa.Column(
            "evaluated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("current_price", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("day_change_pct", sa.Numeric(precision=9, scale=4), nullable=True),
        sa.Column(
            "unrealized_pnl_pct", sa.Numeric(precision=9, scale=4), nullable=True
        ),
        sa.Column("bias_1d", sa.String(length=32), nullable=True),
        sa.Column("confidence_1d", sa.Numeric(precision=4, scale=3), nullable=True),
        sa.Column("bias_5d", sa.String(length=32), nullable=True),
        sa.Column("confidence_5d", sa.Numeric(precision=4, scale=3), nullable=True),
        sa.Column("bias_20d", sa.String(length=32), nullable=True),
        sa.Column("confidence_20d", sa.Numeric(precision=4, scale=3), nullable=True),
        sa.Column("attention_score", sa.Integer(), nullable=True),
        sa.Column("bias_change_1d", sa.String(length=64), nullable=True),
        sa.Column("bias_change_5d", sa.String(length=64), nullable=True),
        sa.Column("bias_change_20d", sa.String(length=64), nullable=True),
        sa.Column("driver_change", sa.String(length=128), nullable=True),
        sa.Column(
            "new_risk_flags", postgresql.JSONB(astext_type=sa.Text()), nullable=True
        ),
        sa.Column(
            "technical_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True
        ),
        sa.Column("news_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("macro_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "fundamentals_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True
        ),
        sa.Column("risk_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "fusion_1d_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True
        ),
        sa.Column(
            "fusion_5d_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True
        ),
        sa.Column(
            "fusion_20d_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True
        ),
        sa.Column("card_summary", sa.Text(), nullable=True),
        sa.Column(
            "what_to_watch", postgresql.JSONB(astext_type=sa.Text()), nullable=True
        ),
        sa.ForeignKeyConstraint(
            ["portfolio_snapshot_id"],
            ["portfolio_snapshots.id"],
            name="fk_position_evaluations_snapshot_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["position_id"],
            ["positions.id"],
            name="fk_position_evaluations_position_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_position_evaluations"),
    )
    op.create_index(
        "ix_position_evaluations_portfolio_snapshot_id",
        "position_evaluations",
        ["portfolio_snapshot_id"],
        unique=False,
    )
    op.create_index(
        "ix_position_evaluations_position_evaluated_at",
        "position_evaluations",
        ["position_id", "evaluated_at"],
        unique=False,
    )

    op.create_table(
        "evaluation_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("portfolio_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("snapshot_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("trigger", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="100"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["portfolio_id"],
            ["portfolios.id"],
            name="fk_evaluation_jobs_portfolio_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["snapshot_id"],
            ["portfolio_snapshots.id"],
            name="fk_evaluation_jobs_snapshot_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_evaluation_jobs"),
        sa.UniqueConstraint(
            "idempotency_key", name="uq_evaluation_jobs_idempotency_key"
        ),
    )
    op.create_index(
        "ix_evaluation_jobs_portfolio_id",
        "evaluation_jobs",
        ["portfolio_id"],
        unique=False,
    )
    op.create_index(
        "ix_evaluation_jobs_snapshot_id",
        "evaluation_jobs",
        ["snapshot_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_evaluation_jobs_snapshot_id", table_name="evaluation_jobs")
    op.drop_index("ix_evaluation_jobs_portfolio_id", table_name="evaluation_jobs")
    op.drop_table("evaluation_jobs")
    op.drop_index(
        "ix_position_evaluations_position_evaluated_at",
        table_name="position_evaluations",
    )
    op.drop_index(
        "ix_position_evaluations_portfolio_snapshot_id",
        table_name="position_evaluations",
    )
    op.drop_table("position_evaluations")
    op.drop_index(
        "ix_portfolio_snapshots_portfolio_evaluated_at",
        table_name="portfolio_snapshots",
    )
    op.drop_index("ix_portfolio_snapshots_portfolio_id", table_name="portfolio_snapshots")
    op.drop_table("portfolio_snapshots")
