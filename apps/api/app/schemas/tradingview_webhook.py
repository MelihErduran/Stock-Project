from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TradingViewWebhookRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=16)
    timeframe: str = Field(min_length=1, max_length=16)
    signal: Literal["bullish", "bearish", "neutral"]
    technical_score: int = Field(ge=0, le=100)
    trend_score: int = Field(ge=-1, le=1)
    momentum_score: int = Field(ge=-1, le=1)
    volume_score: int = Field(ge=-1, le=1)
    relative_volume: Decimal = Field(ge=0)
    atr: Decimal | None = Field(default=None, ge=0)
    price: Decimal | None = Field(default=None, gt=0)
    bar_time: datetime

    @field_validator("symbol")
    @classmethod
    def uppercase_symbol(cls, value: str) -> str:
        return value.upper()


class TradingViewWebhookResponse(BaseModel):
    id: UUID
    status: str
