from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.signal_run import SignalRun

LABEL_TO_SIGNAL_TYPE: dict[str, str] = {
    "strong_bullish": "buy",
    "cautious_bullish": "buy",
    "neutral": "hold",
    "cautious_bearish": "sell",
    "strong_bearish": "sell",
    "high_risk_no_trade": "watch",
}

LABEL_TO_TITLE: dict[str, str] = {
    "strong_bullish": "Strong bullish signal",
    "cautious_bullish": "Cautious bullish signal",
    "neutral": "Neutral signal",
    "cautious_bearish": "Cautious bearish signal",
    "strong_bearish": "Strong bearish signal",
    "high_risk_no_trade": "High risk — watch only",
}


class SignalResponse(BaseModel):
    id: UUID
    symbol: str
    signal_type: str
    title: str
    summary: str
    confidence: int
    source: str
    created_at: datetime

    @classmethod
    def from_signal_run(cls, run: SignalRun) -> "SignalResponse":
        confidence_pct = int(float(run.confidence) * 100)
        return cls(
            id=run.id,
            symbol=run.symbol,
            signal_type=LABEL_TO_SIGNAL_TYPE.get(run.signal_label, "hold"),
            title=LABEL_TO_TITLE.get(run.signal_label, run.signal_label.replace("_", " ")),
            summary=run.explanation,
            confidence=confidence_pct,
            source="tradingview" if run.technical_signal_id else "seed",
            created_at=run.created_at,
        )


class SignalsResponse(BaseModel):
    items: list[SignalResponse]
