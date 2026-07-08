from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.paper_trade import PaperTrade


class PaperTradeCreateRequest(BaseModel):
    signal_run_id: UUID
    entry_price: Decimal | None = Field(default=None, gt=0)


class PaperTradeCloseRequest(BaseModel):
    exit_price: Decimal | None = Field(default=None, gt=0)


class PaperTradeResponse(BaseModel):
    id: UUID
    signal_run_id: UUID
    symbol: str
    direction: Literal["long", "short"]
    entry_price: Decimal
    entry_time: datetime
    exit_price: Decimal | None
    exit_time: datetime | None
    status: Literal["open", "closed"]
    pnl_percent: Decimal | None
    created_at: datetime
    pricing_model: str = "gbm"
    estimated_exit_price: Decimal | None = None

    @classmethod
    def from_trade(
        cls,
        trade: PaperTrade,
        *,
        estimated_exit_price: Decimal | None = None,
    ) -> "PaperTradeResponse":
        return cls(
            id=trade.id,
            signal_run_id=trade.signal_run_id,
            symbol=trade.symbol,
            direction=trade.direction,  # type: ignore[arg-type]
            entry_price=trade.entry_price,
            entry_time=trade.entry_time,
            exit_price=trade.exit_price,
            exit_time=trade.exit_time,
            status=trade.status,  # type: ignore[arg-type]
            pnl_percent=trade.pnl_percent,
            created_at=trade.created_at,
            pricing_model="gbm",
            estimated_exit_price=estimated_exit_price,
        )


class PaperTradesResponse(BaseModel):
    items: list[PaperTradeResponse]
