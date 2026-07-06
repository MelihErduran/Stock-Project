from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class TradingViewWebhookRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=16)
    signal_type: Literal["buy", "sell", "hold", "watch"]
    title: str = Field(min_length=1, max_length=256)
    summary: str = ""
    confidence: int = Field(default=50, ge=0, le=100)

    @field_validator("symbol")
    @classmethod
    def uppercase_symbol(cls, value: str) -> str:
        return value.upper()


class TradingViewWebhookResponse(BaseModel):
    id: UUID
    status: str
