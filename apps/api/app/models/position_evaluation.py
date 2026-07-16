import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

EVALUATION_STATUSES = ("pending", "running", "done", "failed")


class PositionEvaluation(Base):
    __tablename__ = "position_evaluations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    portfolio_snapshot_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("portfolio_snapshots.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    position_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("positions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    symbol: Mapped[str] = mapped_column(String(16), nullable=False)
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    current_price: Mapped[Decimal | None] = mapped_column(Numeric(18, 4), nullable=True)
    day_change_pct: Mapped[Decimal | None] = mapped_column(Numeric(9, 4), nullable=True)
    unrealized_pnl_pct: Mapped[Decimal | None] = mapped_column(
        Numeric(9, 4), nullable=True
    )
    # Day 3 stores the single fusion result in the 5d fields; 1d/20d arrive on Day 4.
    bias_1d: Mapped[str | None] = mapped_column(String(32), nullable=True)
    confidence_1d: Mapped[Decimal | None] = mapped_column(Numeric(4, 3), nullable=True)
    bias_5d: Mapped[str | None] = mapped_column(String(32), nullable=True)
    confidence_5d: Mapped[Decimal | None] = mapped_column(Numeric(4, 3), nullable=True)
    bias_20d: Mapped[str | None] = mapped_column(String(32), nullable=True)
    confidence_20d: Mapped[Decimal | None] = mapped_column(Numeric(4, 3), nullable=True)
    attention_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bias_change_1d: Mapped[str | None] = mapped_column(String(64), nullable=True)
    bias_change_5d: Mapped[str | None] = mapped_column(String(64), nullable=True)
    bias_change_20d: Mapped[str | None] = mapped_column(String(64), nullable=True)
    driver_change: Mapped[str | None] = mapped_column(String(128), nullable=True)
    new_risk_flags: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    technical_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    news_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    macro_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    fundamentals_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    risk_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    fusion_1d_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    fusion_5d_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    fusion_20d_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    card_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    what_to_watch: Mapped[list | None] = mapped_column(JSONB, nullable=True)

    snapshot = relationship("PortfolioSnapshot", back_populates="position_evaluations")
    position = relationship("Position")
