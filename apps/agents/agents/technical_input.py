from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field


class TechnicalSignalInput(BaseModel):
    symbol: str
    timeframe: str
    signal: str
    technical_score: int = Field(ge=0, le=100)
    trend_score: int = Field(ge=-1, le=1)
    momentum_score: int = Field(ge=-1, le=1)
    volume_score: int = Field(ge=-1, le=1)
    relative_volume: float
    atr: float | None = None
    bar_time: datetime
    source: str = "tradingview"

    def to_prompt_json(self) -> str:
        return self.model_dump_json()
