from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class WatchlistItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    symbol: str
    company_name: str
    price_change_pct: Decimal
    sort_order: int
    created_at: datetime


class WatchlistResponse(BaseModel):
    items: list[WatchlistItemResponse]
