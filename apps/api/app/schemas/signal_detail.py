from datetime import datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.models.agent_output import AgentOutputRecord
from app.models.paper_trade import PaperTrade
from app.models.signal_run import SignalRun
from app.schemas.paper_trade import PaperTradeResponse
from app.schemas.signal import LABEL_TO_SIGNAL_TYPE, LABEL_TO_TITLE, SignalResponse
from app.services.paper_trades import estimate_exit_price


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
    derived_entry_price: Decimal | None = None
    paper_trade_status: Literal["none", "open", "closed"] = "none"
    paper_trade: PaperTradeResponse | None = None

    @classmethod
    def build(
        cls,
        signal_run: SignalRun,
        agent_outputs: list[AgentOutputRecord],
        derived_entry_price: Decimal | None,
        paper_trade: PaperTrade | None,
        db: Session | None = None,
    ) -> "SignalDetailResponse":
        status: Literal["none", "open", "closed"] = "none"
        trade_response: PaperTradeResponse | None = None
        if paper_trade is not None:
            status = paper_trade.status  # type: ignore[assignment]
            estimated_exit = None
            if paper_trade.status == "open" and db is not None:
                estimated_exit = estimate_exit_price(db, paper_trade)
            trade_response = PaperTradeResponse.from_trade(
                paper_trade,
                estimated_exit_price=estimated_exit,
            )

        return cls(
            signal=SignalDetailSignal.from_signal_run(signal_run),
            agent_outputs=[AgentOutputView.from_record(row) for row in agent_outputs],
            derived_entry_price=derived_entry_price,
            paper_trade_status=status,
            paper_trade=trade_response,
        )
