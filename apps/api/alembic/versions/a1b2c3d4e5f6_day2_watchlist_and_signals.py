"""day2 watchlist and signals

Revision ID: a1b2c3d4e5f6
Revises: 12e5200a9107
Create Date: 2026-07-06 10:20:00.000000

"""

from datetime import datetime, timedelta, timezone
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str], None] = "12e5200a9107"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

watchlist_table = sa.table(
    "watchlist_items",
    sa.column("id", postgresql.UUID(as_uuid=True)),
    sa.column("symbol", sa.String),
    sa.column("company_name", sa.String),
    sa.column("price_change_pct", sa.Numeric),
    sa.column("sort_order", sa.Integer),
)

signals_table = sa.table(
    "signals",
    sa.column("id", postgresql.UUID(as_uuid=True)),
    sa.column("symbol", sa.String),
    sa.column("signal_type", sa.String),
    sa.column("title", sa.String),
    sa.column("summary", sa.Text),
    sa.column("confidence", sa.Integer),
    sa.column("source", sa.String),
    sa.column("created_at", sa.DateTime(timezone=True)),
)


def upgrade() -> None:
    op.create_table(
        "watchlist_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("symbol", sa.String(length=16), nullable=False),
        sa.Column("company_name", sa.String(length=128), nullable=False),
        sa.Column("price_change_pct", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("symbol"),
    )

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

    op.bulk_insert(
        watchlist_table,
        [
            {
                "id": "11111111-1111-4111-8111-111111111101",
                "symbol": "NVDA",
                "company_name": "NVIDIA Corp",
                "price_change_pct": 2.34,
                "sort_order": 1,
            },
            {
                "id": "11111111-1111-4111-8111-111111111102",
                "symbol": "AAPL",
                "company_name": "Apple Inc",
                "price_change_pct": -0.82,
                "sort_order": 2,
            },
            {
                "id": "11111111-1111-4111-8111-111111111103",
                "symbol": "TSLA",
                "company_name": "Tesla Inc",
                "price_change_pct": 1.15,
                "sort_order": 3,
            },
            {
                "id": "11111111-1111-4111-8111-111111111104",
                "symbol": "MSFT",
                "company_name": "Microsoft Corp",
                "price_change_pct": 0.47,
                "sort_order": 4,
            },
            {
                "id": "11111111-1111-4111-8111-111111111105",
                "symbol": "AMZN",
                "company_name": "Amazon.com Inc",
                "price_change_pct": -1.23,
                "sort_order": 5,
            },
            {
                "id": "11111111-1111-4111-8111-111111111106",
                "symbol": "SPY",
                "company_name": "SPDR S&P 500 ETF",
                "price_change_pct": -0.31,
                "sort_order": 6,
            },
        ],
    )

    now = datetime.now(timezone.utc)

    op.bulk_insert(
        signals_table,
        [
            {
                "id": "22222222-2222-4222-8222-222222222201",
                "symbol": "NVDA",
                "signal_type": "buy",
                "title": "Unusual volume spike above 20-day average",
                "summary": "Volume is 2.4x the 20-day average with price holding above VWAP. Momentum scanners flag a potential continuation setup.",
                "confidence": 82,
                "source": "volume",
                "created_at": now - timedelta(hours=2),
            },
            {
                "id": "22222222-2222-4222-8222-222222222202",
                "symbol": "AAPL",
                "signal_type": "hold",
                "title": "P/E in line with sector median",
                "summary": "Fundamentals remain stable with services revenue offsetting hardware softness. No clear edge for a new position.",
                "confidence": 61,
                "source": "fundamentals",
                "created_at": now - timedelta(hours=4),
            },
            {
                "id": "22222222-2222-4222-8222-222222222203",
                "symbol": "TSLA",
                "signal_type": "watch",
                "title": "Delivery numbers due this week",
                "summary": "Q2 delivery report expected Wednesday. Options imply elevated move; wait for confirmation before sizing.",
                "confidence": 55,
                "source": "news",
                "created_at": now - timedelta(hours=6),
            },
            {
                "id": "22222222-2222-4222-8222-222222222204",
                "symbol": "SPY",
                "signal_type": "sell",
                "title": "Fed dot plot shifted hawkish",
                "summary": "Latest FOMC projections suggest fewer cuts in 2026. Risk-off tone across cyclicals; reduce broad beta exposure.",
                "confidence": 74,
                "source": "macro",
                "created_at": now - timedelta(hours=8),
            },
            {
                "id": "22222222-2222-4222-8222-222222222205",
                "symbol": "MSFT",
                "signal_type": "buy",
                "title": "Azure growth re-accelerating in channel checks",
                "summary": "Mock channel data points to cloud bookings above consensus. AI capex cycle supports sustained enterprise spend.",
                "confidence": 78,
                "source": "fundamentals",
                "created_at": now - timedelta(hours=10),
            },
            {
                "id": "22222222-2222-4222-8222-222222222206",
                "symbol": "AMZN",
                "signal_type": "watch",
                "title": "Retail margins under pressure from promo activity",
                "summary": "Competitor discounting may compress near-term margins. AWS offset likely but watch next earnings guide.",
                "confidence": 58,
                "source": "news",
                "created_at": now - timedelta(hours=12),
            },
            {
                "id": "22222222-2222-4222-8222-222222222207",
                "symbol": "NVDA",
                "signal_type": "hold",
                "title": "RSI approaching overbought on daily chart",
                "summary": "Trend remains intact but short-term extension suggests waiting for a pullback before adding size.",
                "confidence": 67,
                "source": "volume",
                "created_at": now - timedelta(hours=14),
            },
            {
                "id": "22222222-2222-4222-8222-222222222208",
                "symbol": "AAPL",
                "signal_type": "buy",
                "title": "Institutional accumulation on pullbacks",
                "summary": "Mock flow data shows net buying on three consecutive down days. Support zone holding near 50-day MA.",
                "confidence": 71,
                "source": "volume",
                "created_at": now - timedelta(hours=18),
            },
        ],
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_signals_symbol"), table_name="signals")
    op.drop_table("signals")
    op.drop_table("watchlist_items")
