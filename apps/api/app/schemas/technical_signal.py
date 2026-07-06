from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class TechnicalSignalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    symbol: str
    source: str
    timeframe: str
    signal: str
    technical_score: int
    trend_score: int
    momentum_score: int
    volume_score: int
    relative_volume: Decimal
    atr: Decimal | None
    bar_time: datetime
    received_at: datetime


class TechnicalSignalsResponse(BaseModel):
    items: list[TechnicalSignalResponse]
