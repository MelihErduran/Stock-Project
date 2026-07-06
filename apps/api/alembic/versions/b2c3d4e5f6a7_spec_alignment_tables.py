"""spec alignment technical_signals and signal_runs

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-07-06 12:15:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "b2c3d4e5f6a7"
down_revision: Union[str, Sequence[str], None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "technical_signals",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("symbol", sa.String(length=16), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("timeframe", sa.String(length=16), nullable=False),
        sa.Column("signal", sa.String(length=16), nullable=False),
        sa.Column("technical_score", sa.Integer(), nullable=False),
        sa.Column("trend_score", sa.Integer(), nullable=False),
        sa.Column("momentum_score", sa.Integer(), nullable=False),
        sa.Column("volume_score", sa.Integer(), nullable=False),
        sa.Column("relative_volume", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("atr", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("bar_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "received_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_technical_signals_symbol"), "technical_signals", ["symbol"], unique=False
    )

    op.create_table(
        "signal_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("technical_signal_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("symbol", sa.String(length=16), nullable=False),
        sa.Column("final_score", sa.Integer(), nullable=False),
        sa.Column("signal_label", sa.String(length=32), nullable=False),
        sa.Column("confidence", sa.Numeric(precision=4, scale=2), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("risk_level", sa.String(length=16), nullable=False),
        sa.Column("invalidation_condition", sa.Text(), nullable=False),
        sa.Column("recommended_mode", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["technical_signal_id"], ["technical_signals.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_signal_runs_symbol"), "signal_runs", ["symbol"], unique=False
    )
    op.create_index(
        op.f("ix_signal_runs_technical_signal_id"),
        "signal_runs",
        ["technical_signal_id"],
        unique=False,
    )

    op.execute(
        """
        INSERT INTO signal_runs (
            id, technical_signal_id, symbol, final_score, signal_label,
            confidence, explanation, risk_level, invalidation_condition,
            recommended_mode, created_at
        )
        SELECT
            id,
            NULL,
            symbol,
            confidence,
            CASE signal_type
                WHEN 'buy' THEN 'cautious_bullish'
                WHEN 'sell' THEN 'cautious_bearish'
                ELSE 'neutral'
            END,
            ROUND(confidence::numeric / 100.0, 2),
            title || E'\\n\\n' || summary,
            CASE
                WHEN signal_type = 'sell' THEN 'high'
                WHEN signal_type = 'watch' THEN 'medium'
                ELSE 'low'
            END,
            'Review if price action invalidates the original thesis.',
            'paper_trade_only',
            created_at
        FROM signals
        """
    )

    op.drop_index(op.f("ix_signals_symbol"), table_name="signals")
    op.drop_table("signals")


def downgrade() -> None:
    op.create_table(
        "signals",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("symbol", sa.String(length=16), nullable=False),
        sa.Column("signal_type", sa.String(length=16), nullable=False),
        sa.Column("title", sa.String(length=256), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_signals_symbol"), "signals", ["symbol"], unique=False)

    op.execute(
        """
        INSERT INTO signals (
            id, symbol, signal_type, title, summary, confidence, source, created_at
        )
        SELECT
            id,
            symbol,
            CASE signal_label
                WHEN 'cautious_bullish' THEN 'buy'
                WHEN 'strong_bullish' THEN 'buy'
                WHEN 'cautious_bearish' THEN 'sell'
                WHEN 'strong_bearish' THEN 'sell'
                ELSE 'hold'
            END,
            split_part(explanation, E'\\n\\n', 1),
            COALESCE(NULLIF(split_part(explanation, E'\\n\\n', 2), ''), explanation),
            ROUND(confidence * 100)::integer,
            CASE WHEN technical_signal_id IS NULL THEN 'seed' ELSE 'tradingview' END,
            created_at
        FROM signal_runs
        """
    )

    op.drop_index(op.f("ix_signal_runs_technical_signal_id"), table_name="signal_runs")
    op.drop_index(op.f("ix_signal_runs_symbol"), table_name="signal_runs")
    op.drop_table("signal_runs")
    op.drop_index(op.f("ix_technical_signals_symbol"), table_name="technical_signals")
    op.drop_table("technical_signals")
