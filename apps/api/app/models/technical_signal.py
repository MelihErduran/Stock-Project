import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Integer, Numeric, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class TechnicalSignal(Base):
    __tablename__ = "technical_signals"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    symbol: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="tradingview")
    timeframe: Mapped[str] = mapped_column(String(16), nullable=False)
    signal: Mapped[str] = mapped_column(String(16), nullable=False)
    technical_score: Mapped[int] = mapped_column(Integer, nullable=False)
    trend_score: Mapped[int] = mapped_column(Integer, nullable=False)
    momentum_score: Mapped[int] = mapped_column(Integer, nullable=False)
    volume_score: Mapped[int] = mapped_column(Integer, nullable=False)
    relative_volume: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    atr: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    bar_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
