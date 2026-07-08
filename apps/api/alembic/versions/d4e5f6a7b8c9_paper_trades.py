"""paper_trades table and technical_signals.price

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
Create Date: 2026-07-08 12:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "d4e5f6a7b8c9"
down_revision: Union[str, Sequence[str], None] = "c3d4e5f6a7b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "technical_signals",
        sa.Column("price", sa.Numeric(precision=12, scale=4), nullable=True),
    )

    op.create_table(
        "paper_trades",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("signal_run_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("symbol", sa.String(length=16), nullable=False),
        sa.Column("direction", sa.String(length=8), nullable=False),
        sa.Column("entry_price", sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column("entry_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("exit_price", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("exit_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("pnl_percent", sa.Numeric(precision=8, scale=4), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["signal_run_id"], ["signal_runs.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_paper_trades_signal_run_id"),
        "paper_trades",
        ["signal_run_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_paper_trades_symbol"),
        "paper_trades",
        ["symbol"],
        unique=False,
    )
    op.create_index(
        op.f("ix_paper_trades_user_id"),
        "paper_trades",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_paper_trades_created_at"),
        "paper_trades",
        ["created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_paper_trades_created_at"), table_name="paper_trades")
    op.drop_index(op.f("ix_paper_trades_user_id"), table_name="paper_trades")
    op.drop_index(op.f("ix_paper_trades_symbol"), table_name="paper_trades")
    op.drop_index(op.f("ix_paper_trades_signal_run_id"), table_name="paper_trades")
    op.drop_table("paper_trades")
    op.drop_column("technical_signals", "price")
