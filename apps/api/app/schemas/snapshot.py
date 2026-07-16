from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class RefreshAcceptedResponse(BaseModel):
    snapshot_id: UUID
    job_id: UUID
    status: str = "accepted"


class SnapshotStatusResponse(BaseModel):
    snapshot_id: UUID
    status: str
    phase: str
    positions_total: int
    positions_done: int
    cache_hits: int
    cache_misses: int
    error: str | None = None
    revision: int
    snapshot_date: date


class PositionEvaluationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    position_id: UUID
    symbol: str
    evaluated_at: datetime
    status: str
    error: str | None
    current_price: Decimal | None
    day_change_pct: Decimal | None
    unrealized_pnl_pct: Decimal | None
    bias_1d: str | None
    confidence_1d: Decimal | None
    bias_5d: str | None
    confidence_5d: Decimal | None
    bias_20d: str | None
    confidence_20d: Decimal | None
    attention_score: int | None
    bias_change_1d: str | None = None
    bias_change_5d: str | None = None
    bias_change_20d: str | None = None
    driver_change: str | None = None
    new_risk_flags: list[str] | None = None
    card_summary: str | None
    what_to_watch: list[str] | None = None
    technical_json: dict | None = None
    news_json: dict | None = None
    macro_json: dict | None = None
    fundamentals_json: dict | None = None
    risk_json: dict | None = None
    fusion_1d_json: dict | None = None
    fusion_5d_json: dict | None = None
    fusion_20d_json: dict | None = None


class PositionHistoryPoint(BaseModel):
    snapshot_id: UUID
    snapshot_date: date
    revision: int
    evaluated_at: datetime
    status: str
    bias_1d: str | None
    bias_5d: str | None
    bias_20d: str | None
    attention_score: int | None
    current_price: Decimal | None
    day_change_pct: Decimal | None
    card_summary: str | None
    bias_change_5d: str | None = None


class PositionHistoryResponse(BaseModel):
    position_id: UUID
    symbol: str
    items: list[PositionHistoryPoint]


class PositionDetailResponse(BaseModel):
    position_id: UUID
    portfolio_id: UUID
    portfolio_name: str
    symbol: str
    shares: Decimal
    cost_basis_per_share: Decimal
    acquired_date: date | None
    latest_evaluation: PositionEvaluationResponse | None = None


class SnapshotSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    snapshot_date: date
    revision: int
    evaluated_at: datetime
    status: str
    phase: str
    positions_total: int
    positions_done: int
    total_value: Decimal | None
    day_pnl: Decimal | None
    day_pnl_pct: Decimal | None
    error: str | None


class SnapshotDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    portfolio_id: UUID
    snapshot_date: date
    revision: int
    evaluated_at: datetime
    status: str
    phase: str
    positions_total: int
    positions_done: int
    total_value: Decimal | None
    day_pnl: Decimal | None
    day_pnl_pct: Decimal | None
    total_unrealized_pnl: Decimal | None
    total_unrealized_pct: Decimal | None
    metrics_json: dict | None
    portfolio_agent_json: dict | None
    effective_agent_mode: str | None
    cache_hits: int
    cache_misses: int
    error: str | None
    position_evaluations: list[PositionEvaluationResponse] = Field(default_factory=list)
