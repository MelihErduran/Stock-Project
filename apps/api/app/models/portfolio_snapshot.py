import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

SNAPSHOT_STATUSES = ("running", "done", "failed", "partial", "cancelled")
SNAPSHOT_PHASES = (
    "fetching_prices",
    "evaluating_positions",
    "portfolio_agent",
    "done",
)


class PortfolioSnapshot(Base):
    __tablename__ = "portfolio_snapshots"
    __table_args__ = (
        UniqueConstraint(
            "portfolio_id",
            "snapshot_date",
            "revision",
            name="uq_portfolio_snapshots_portfolio_date_revision",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    portfolio_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("portfolios.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="running")
    phase: Mapped[str] = mapped_column(
        String(32), nullable=False, default="fetching_prices"
    )
    positions_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    positions_done: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_value: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    day_pnl: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    day_pnl_pct: Mapped[Decimal | None] = mapped_column(Numeric(9, 4), nullable=True)
    total_unrealized_pnl: Mapped[Decimal | None] = mapped_column(
        Numeric(18, 2), nullable=True
    )
    total_unrealized_pct: Mapped[Decimal | None] = mapped_column(
        Numeric(9, 4), nullable=True
    )
    metrics_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    portfolio_agent_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    effective_agent_mode: Mapped[str | None] = mapped_column(String(32), nullable=True)
    cache_hits: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cache_misses: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    portfolio = relationship("Portfolio", back_populates="snapshots")
    position_evaluations = relationship(
        "PositionEvaluation",
        back_populates="snapshot",
        cascade="all, delete-orphan",
    )
    jobs = relationship(
        "EvaluationJob",
        back_populates="snapshot",
        cascade="all, delete-orphan",
    )
