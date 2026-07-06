from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.signal_run import SignalRun
from app.schemas.signal import SignalResponse, SignalsResponse

router = APIRouter()


@router.get("/signals", response_model=SignalsResponse)
def get_signals(db: Session = Depends(get_db)) -> SignalsResponse:
    items = db.scalars(select(SignalRun).order_by(SignalRun.created_at.desc())).all()
    return SignalsResponse(
        items=[SignalResponse.from_signal_run(item) for item in items]
    )
