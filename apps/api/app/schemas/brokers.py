"""Pydantic schemas for broker linking and purchase lots."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class RobinhoodLinkResponse(BaseModel):
    portal_url: str
    connection_id: UUID


class BrokerConnectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    provider: str
    broker_slug: str
    account_name: str | None = None
    portfolio_id: UUID | None = None
    status: str
    last_synced_at: datetime | None = None
    last_sync_error: str | None = None
    position_count: int = 0
    created_at: datetime
    updated_at: datetime


class BrokerConnectionListResponse(BaseModel):
    items: list[BrokerConnectionResponse]


class BrokerSyncAcceptedResponse(BaseModel):
    status: str = "accepted"
    job_id: UUID | None = None
    connection_id: UUID


class BrokerLotResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    symbol: str
    trade_date: date
    price: Decimal
    units: Decimal
    created_at: datetime


class BrokerLotListResponse(BaseModel):
    items: list[BrokerLotResponse]


class RobinhoodLinkRequest(BaseModel):
    redirect_uri: str | None = Field(
        default=None,
        description="Override callback URL; defaults to APP_BASE_URL/v3/brokers/callback",
    )
