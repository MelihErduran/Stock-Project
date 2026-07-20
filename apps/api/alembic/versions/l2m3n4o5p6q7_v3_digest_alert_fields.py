"""v3 digest fields on alerts

Revision ID: l2m3n4o5p6q7
Revises: k1l2m3n4o5p6
Create Date: 2026-07-20 12:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "l2m3n4o5p6q7"
down_revision: Union[str, Sequence[str], None] = "k1l2m3n4o5p6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "alerts",
        sa.Column("kind", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "alerts",
        sa.Column("portfolio_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "alerts",
        sa.Column("snapshot_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "alerts",
        sa.Column("idempotency_key", sa.String(length=192), nullable=True),
    )
    op.add_column(
        "alerts",
        sa.Column(
            "attempt_count", sa.Integer(), nullable=False, server_default="0"
        ),
    )
    op.create_index("ix_alerts_kind", "alerts", ["kind"], unique=False)
    op.create_index(
        "ix_alerts_portfolio_id", "alerts", ["portfolio_id"], unique=False
    )
    op.create_index(
        "ix_alerts_idempotency_key", "alerts", ["idempotency_key"], unique=True
    )
    op.create_foreign_key(
        "fk_alerts_portfolio_id_portfolios",
        "alerts",
        "portfolios",
        ["portfolio_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "fk_alerts_snapshot_id_portfolio_snapshots",
        "alerts",
        "portfolio_snapshots",
        ["snapshot_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_alerts_snapshot_id_portfolio_snapshots", "alerts", type_="foreignkey"
    )
    op.drop_constraint(
        "fk_alerts_portfolio_id_portfolios", "alerts", type_="foreignkey"
    )
    op.drop_index("ix_alerts_idempotency_key", table_name="alerts")
    op.drop_index("ix_alerts_portfolio_id", table_name="alerts")
    op.drop_index("ix_alerts_kind", table_name="alerts")
    op.drop_column("alerts", "attempt_count")
    op.drop_column("alerts", "idempotency_key")
    op.drop_column("alerts", "snapshot_id")
    op.drop_column("alerts", "portfolio_id")
    op.drop_column("alerts", "kind")
