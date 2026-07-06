from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class SignalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    symbol: str
    signal_type: str
    title: str
    summary: str
    confidence: int
    source: str
    created_at: datetime


class SignalsResponse(BaseModel):
    items: list[SignalResponse]
