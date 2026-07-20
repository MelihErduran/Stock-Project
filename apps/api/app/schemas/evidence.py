from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class AgentRunsByDay(BaseModel):
    date: date
    count: int


class FeedbackItem(BaseModel):
    id: UUID
    author_name: str
    content: str
    created_at: datetime


class EvidenceResponse(BaseModel):
    agent_runs_total: int
    agent_runs_today: int
    agent_outputs_total: int
    signals_generated_total: int
    signals_generated_today: int
    alerts_sent_total: int
    alerts_sent_today: int
    risk_blocks_triggered: int
    news_articles_analyzed: int
    active_users: int
    revenue_total: Decimal
    feedback_count: int
    feedback_recent: list[FeedbackItem]
    agent_runs_by_day: list[AgentRunsByDay]
    # v3 portfolio metrics (§14.5)
    v3_active_portfolios: int = 0
    v3_total_positions: int = 0
    v3_snapshots_today: int = 0
    v3_cache_hits_today: int = 0
    v3_cache_misses_today: int = 0
    v3_digest_sent_today: int = 0
    v3_digest_failed_today: int = 0
    v3_position_eval_failures_today: int = 0
    v3_last_successful_snapshot_at: datetime | None = None


class EvidenceSettingsUpdate(BaseModel):
    active_users: int | None = Field(default=None, ge=0)
    revenue_total: Decimal | None = Field(default=None, ge=0)


class EvidenceSettingsResponse(BaseModel):
    active_users: int
    revenue_total: Decimal
    updated_at: datetime


class FeedbackCreate(BaseModel):
    author_name: str = Field(min_length=1, max_length=128)
    content: str = Field(min_length=1, max_length=2000)


class FeedbackResponse(BaseModel):
    id: UUID
    author_name: str
    content: str
    created_at: datetime


class FeedbackListResponse(BaseModel):
    items: list[FeedbackResponse]
