from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel

from app.models.agent_output import AgentOutputRecord
from app.models.signal_run import SignalRun
from app.schemas.signal import LABEL_TO_SIGNAL_TYPE, LABEL_TO_TITLE, SignalResponse


class AgentOutputView(BaseModel):
    agent_name: str
    score: int
    confidence: float
    summary: str
    risks: list[str]
    sources: list[dict[str, Any]]
    raw_json: dict[str, Any]

    @classmethod
    def from_record(cls, record: AgentOutputRecord) -> "AgentOutputView":
        return cls(
            agent_name=record.agent_name,
            score=record.score,
            confidence=float(record.confidence),
            summary=record.summary,
            risks=record.risks or [],
            sources=record.sources or [],
            raw_json=record.raw_json or {},
        )


class SignalDetailSignal(BaseModel):
    id: UUID
    symbol: str
    signal_type: str
    title: str
    summary: str
    confidence: int
    final_score: int
    signal_label: str
    risk_level: str
    invalidation_condition: str
    recommended_mode: str
    source: str
    created_at: datetime

    @classmethod
    def from_signal_run(cls, run: SignalRun) -> "SignalDetailSignal":
        base = SignalResponse.from_signal_run(run)
        return cls(
            id=base.id,
            symbol=base.symbol,
            signal_type=base.signal_type,
            title=base.title,
            summary=base.summary,
            confidence=base.confidence,
            final_score=run.final_score,
            signal_label=run.signal_label,
            risk_level=run.risk_level,
            invalidation_condition=run.invalidation_condition,
            recommended_mode=run.recommended_mode,
            source=base.source,
            created_at=base.created_at,
        )


class SignalDetailResponse(BaseModel):
    signal: SignalDetailSignal
    agent_outputs: list[AgentOutputView]
