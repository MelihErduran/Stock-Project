"""v3 refresh_quotas for on-demand rate limits

Revision ID: k1l2m3n4o5p6
Revises: j0k1l2m3n4o5
Create Date: 2026-07-16 17:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "k1l2m3n4o5p6"
down_revision: Union[str, Sequence[str], None] = "j0k1l2m3n4o5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "refresh_quotas",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("quota_date", sa.Date(), nullable=False),
        sa.Column(
            "manual_refresh_count", sa.Integer(), nullable=False, server_default="0"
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
            name="fk_refresh_quotas_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_refresh_quotas"),
        sa.UniqueConstraint(
            "user_id",
            "quota_date",
            name="uq_refresh_quotas_user_id_quota_date",
        ),
    )
    op.create_index(
        "ix_refresh_quotas_user_id", "refresh_quotas", ["user_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_refresh_quotas_user_id", table_name="refresh_quotas")
    op.drop_table("refresh_quotas")
