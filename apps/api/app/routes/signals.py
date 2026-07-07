from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.agent_output import AgentOutputRecord
from app.models.signal_run import SignalRun
from app.schemas.signal import SignalResponse, SignalsResponse
from app.schemas.signal_detail import (
    AgentOutputView,
    SignalDetailResponse,
    SignalDetailSignal,
)

router = APIRouter()


@router.get("/signals", response_model=SignalsResponse)
def get_signals(db: Session = Depends(get_db)) -> SignalsResponse:
    items = db.scalars(select(SignalRun).order_by(SignalRun.created_at.desc())).all()
    return SignalsResponse(
        items=[SignalResponse.from_signal_run(item) for item in items]
    )


@router.get("/signals/{signal_run_id}", response_model=SignalDetailResponse)
def get_signal_detail(
    signal_run_id: UUID,
    db: Session = Depends(get_db),
) -> SignalDetailResponse:
    signal_run = db.get(SignalRun, signal_run_id)
    if signal_run is None:
        raise HTTPException(status_code=404, detail="Signal not found")

    agent_outputs = db.scalars(
        select(AgentOutputRecord)
        .where(AgentOutputRecord.signal_run_id == signal_run_id)
        .order_by(AgentOutputRecord.agent_name)
    ).all()

    return SignalDetailResponse(
        signal=SignalDetailSignal.from_signal_run(signal_run),
        agent_outputs=[AgentOutputView.from_record(row) for row in agent_outputs],
    )
