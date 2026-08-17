"""Broker connections, lots, and position source

Revision ID: n4o5p6q7r8s9
Revises: m3n4o5p6q7r8
Create Date: 2026-08-10 13:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "n4o5p6q7r8s9"
down_revision: Union[str, Sequence[str], None] = "m3n4o5p6q7r8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "broker_connections",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "provider",
            sa.String(length=32),
            nullable=False,
            server_default="snaptrade",
        ),
        sa.Column(
            "broker_slug",
            sa.String(length=32),
            nullable=False,
            server_default="ROBINHOOD",
        ),
        sa.Column("snaptrade_user_id", sa.String(length=128), nullable=False),
        sa.Column("snaptrade_user_secret_enc", sa.Text(), nullable=False),
        sa.Column("brokerage_authorization_id", sa.String(length=128), nullable=True),
        sa.Column("snaptrade_account_id", sa.String(length=128), nullable=True),
        sa.Column("account_name", sa.String(length=256), nullable=True),
        sa.Column("portfolio_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_sync_error", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_broker_connections_user_id_users",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["portfolio_id"],
            ["portfolios.id"],
            name="fk_broker_connections_portfolio_id_portfolios",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_broker_connections"),
        sa.UniqueConstraint(
            "user_id",
            "snaptrade_account_id",
            name="uq_broker_connections_user_account",
        ),
    )
    op.create_index(
        "ix_broker_connections_user_id",
        "broker_connections",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_broker_connections_portfolio_id",
        "broker_connections",
        ["portfolio_id"],
        unique=False,
    )

    op.create_table(
        "broker_lots",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "broker_connection_id", postgresql.UUID(as_uuid=True), nullable=False
        ),
        sa.Column("portfolio_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("symbol", sa.String(length=16), nullable=False),
        sa.Column("trade_date", sa.Date(), nullable=False),
        sa.Column("price", sa.Numeric(precision=20, scale=4), nullable=False),
        sa.Column("units", sa.Numeric(precision=20, scale=8), nullable=False),
        sa.Column("snaptrade_activity_id", sa.String(length=128), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["broker_connection_id"],
            ["broker_connections.id"],
            name="fk_broker_lots_broker_connection_id_broker_connections",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["portfolio_id"],
            ["portfolios.id"],
            name="fk_broker_lots_portfolio_id_portfolios",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_broker_lots"),
        sa.UniqueConstraint(
            "broker_connection_id",
            "snaptrade_activity_id",
            name="uq_broker_lots_connection_activity",
        ),
    )
    op.create_index(
        "ix_broker_lots_broker_connection_id",
        "broker_lots",
        ["broker_connection_id"],
        unique=False,
    )
    op.create_index(
        "ix_broker_lots_portfolio_id",
        "broker_lots",
        ["portfolio_id"],
        unique=False,
    )
    op.create_index(
        "ix_broker_lots_portfolio_symbol_date",
        "broker_lots",
        ["portfolio_id", "symbol", "trade_date"],
        unique=False,
    )

    op.add_column(
        "positions",
        sa.Column(
            "source",
            sa.String(length=32),
            nullable=False,
            server_default="manual",
        ),
    )


def downgrade() -> None:
    op.drop_column("positions", "source")
    op.drop_index(
        "ix_broker_lots_portfolio_symbol_date", table_name="broker_lots"
    )
    op.drop_index("ix_broker_lots_portfolio_id", table_name="broker_lots")
    op.drop_index("ix_broker_lots_broker_connection_id", table_name="broker_lots")
    op.drop_table("broker_lots")
    op.drop_index(
        "ix_broker_connections_portfolio_id", table_name="broker_connections"
    )
    op.drop_index("ix_broker_connections_user_id", table_name="broker_connections")
    op.drop_table("broker_connections")
