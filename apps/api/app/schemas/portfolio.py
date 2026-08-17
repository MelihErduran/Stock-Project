from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.portfolio import WEIGHT_PRESETS
from app.services.universe import resolve_symbol

NonNegativeDecimal = Annotated[Decimal, Field(ge=0)]
PositiveDecimal = Annotated[Decimal, Field(gt=0)]
BulkMode = Literal["merge", "replace"]


def _validate_timezone(value: str) -> str:
    name = value.strip()
    if not name:
        raise ValueError("Timezone is required")
    try:
        ZoneInfo(name)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Unknown timezone: {name}") from exc
    return name


def _validate_weight_preset(value: str) -> str:
    preset = value.strip().lower()
    if preset not in WEIGHT_PRESETS:
        allowed = ", ".join(WEIGHT_PRESETS)
        raise ValueError(f"Unsupported weight preset. Allowed: {allowed}")
    return preset


class PortfolioCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    timezone: str = Field(default="America/New_York", min_length=1, max_length=64)
    weight_preset: str = Field(default="balanced", min_length=1, max_length=32)
    email_digest_enabled: bool = False
    email_digest_hour: int = Field(default=8, ge=0, le=23)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        name = value.strip()
        if not name:
            raise ValueError("Portfolio name cannot be blank")
        return name

    @field_validator("timezone")
    @classmethod
    def check_timezone(cls, value: str) -> str:
        return _validate_timezone(value)

    @field_validator("weight_preset")
    @classmethod
    def check_weight_preset(cls, value: str) -> str:
        return _validate_weight_preset(value)


class PortfolioUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    timezone: str = Field(min_length=1, max_length=64)
    weight_preset: str = Field(min_length=1, max_length=32)
    email_digest_enabled: bool
    email_digest_hour: int = Field(ge=0, le=23)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        name = value.strip()
        if not name:
            raise ValueError("Portfolio name cannot be blank")
        return name

    @field_validator("timezone")
    @classmethod
    def check_timezone(cls, value: str) -> str:
        return _validate_timezone(value)

    @field_validator("weight_preset")
    @classmethod
    def check_weight_preset(cls, value: str) -> str:
        return _validate_weight_preset(value)


class PositionCreate(BaseModel):
    symbol: str = Field(min_length=1, max_length=16)
    shares: PositiveDecimal
    cost_basis_per_share: NonNegativeDecimal
    acquired_date: date | None = None

    @field_validator("symbol")
    @classmethod
    def check_symbol(cls, value: str) -> str:
        try:
            return resolve_symbol(value)
        except ValueError as exc:
            raise ValueError(str(exc)) from exc

    @model_validator(mode="after")
    def check_acquired_date(self) -> "PositionCreate":
        if self.acquired_date is not None and self.acquired_date > date.today():
            raise ValueError("acquired_date cannot be in the future")
        return self


class PositionUpdate(BaseModel):
    symbol: str = Field(min_length=1, max_length=16)
    shares: PositiveDecimal
    cost_basis_per_share: NonNegativeDecimal
    acquired_date: date | None = None

    @field_validator("symbol")
    @classmethod
    def check_symbol(cls, value: str) -> str:
        try:
            return resolve_symbol(value)
        except ValueError as exc:
            raise ValueError(str(exc)) from exc

    @model_validator(mode="after")
    def check_acquired_date(self) -> "PositionUpdate":
        if self.acquired_date is not None and self.acquired_date > date.today():
            raise ValueError("acquired_date cannot be in the future")
        return self


class PositionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    portfolio_id: UUID
    symbol: str
    shares: Decimal
    cost_basis_per_share: Decimal
    acquired_date: date | None
    source: str = "manual"
    created_at: datetime
    updated_at: datetime

    @field_validator("source", mode="before")
    @classmethod
    def default_source(cls, value: str | None) -> str:
        return value or "manual"


class PortfolioSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    timezone: str
    weight_preset: str
    email_digest_enabled: bool
    email_digest_hour: int
    position_count: int
    created_at: datetime
    updated_at: datetime


class PortfolioDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    timezone: str
    weight_preset: str
    email_digest_enabled: bool
    email_digest_hour: int
    positions: list[PositionResponse]
    created_at: datetime
    updated_at: datetime


class DigestPreviewResponse(BaseModel):
    subject: str
    text_body: str
    html_body: str
    portfolio_id: UUID
    snapshot_id: UUID
    local_date: date
    idempotency_key: str


class DigestFailureItem(BaseModel):
    id: UUID
    portfolio_id: UUID | None
    subject: str
    error_message: str | None
    attempt_count: int
    created_at: datetime


class DigestFailuresResponse(BaseModel):
    items: list[DigestFailureItem]


class PositionListResponse(BaseModel):
    items: list[PositionResponse]


class BulkPositionInput(BaseModel):
    """Loose row input for bulk JSON so invalid rows become rejected entries."""

    symbol: str = ""
    shares: str | float | int | Decimal | None = None
    cost_basis_per_share: str | float | int | Decimal | None = None
    acquired_date: str | date | None = None


class BulkPositionsRequest(BaseModel):
    mode: BulkMode = "merge"
    positions: list[BulkPositionInput] = Field(default_factory=list)


class BulkRejectedRow(BaseModel):
    row: int
    symbol: str | None = None
    reason: str


class BulkPositionsResponse(BaseModel):
    accepted: list[PositionResponse]
    rejected: list[BulkRejectedRow]
    warnings: list[str] = Field(default_factory=list)


class UniverseSymbolItem(BaseModel):
    symbol: str
    company_name: str


class UniverseSymbolsResponse(BaseModel):
    items: list[UniverseSymbolItem]


class SectorMetadataResponse(BaseModel):
    symbol: str
    company_name: str | None = None
    sector: str
    industry: str | None = None
    macro_tag: str
    source: str
