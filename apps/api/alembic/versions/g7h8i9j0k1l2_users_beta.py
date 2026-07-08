"""users table and per-user watchlists

Revision ID: g7h8i9j0k1l2
Revises: f6a7b8c9d0e1
Create Date: 2026-07-08 16:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "g7h8i9j0k1l2"
down_revision: Union[str, Sequence[str], None] = "f6a7b8c9d0e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DEMO_USER_ID = "22222222-2222-4222-8222-222222222222"
DEMO_PASSWORD_HASH = (
    "$2b$12$Ms26h/kHR0OLyHyXbdFL1OszOjM6EuNpODyjKXodT6BVM3mT1bZhi"
)


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("plan", sa.String(length=32), nullable=False),
        sa.Column("onboarding_completed", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )

    users_table = sa.table(
        "users",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("email", sa.String),
        sa.column("password_hash", sa.String),
        sa.column("name", sa.String),
        sa.column("role", sa.String),
        sa.column("plan", sa.String),
        sa.column("onboarding_completed", sa.Boolean),
    )
    op.bulk_insert(
        users_table,
        [
            {
                "id": DEMO_USER_ID,
                "email": "demo@signalos.app",
                "password_hash": DEMO_PASSWORD_HASH,
                "name": "Demo User",
                "role": "retail_trader",
                "plan": "beta",
                "onboarding_completed": True,
            }
        ],
    )

    op.add_column(
        "watchlist_items",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.execute(
        sa.text(
            "UPDATE watchlist_items SET user_id = CAST(:user_id AS uuid)"
        ).bindparams(user_id=DEMO_USER_ID)
    )
    op.alter_column("watchlist_items", "user_id", nullable=False)
    op.create_index(
        op.f("ix_watchlist_items_user_id"), "watchlist_items", ["user_id"], unique=False
    )
    op.create_foreign_key(
        "fk_watchlist_items_user_id_users",
        "watchlist_items",
        "users",
        ["user_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.drop_constraint("watchlist_items_symbol_key", "watchlist_items", type_="unique")
    op.create_unique_constraint(
        "uq_watchlist_items_user_symbol", "watchlist_items", ["user_id", "symbol"]
    )


def downgrade() -> None:
    op.drop_constraint("uq_watchlist_items_user_symbol", "watchlist_items", type_="unique")
    op.create_unique_constraint("watchlist_items_symbol_key", "watchlist_items", ["symbol"])
    op.drop_constraint("fk_watchlist_items_user_id_users", "watchlist_items", type_="foreignkey")
    op.drop_index(op.f("ix_watchlist_items_user_id"), table_name="watchlist_items")
    op.drop_column("watchlist_items", "user_id")
    op.drop_table("users")
