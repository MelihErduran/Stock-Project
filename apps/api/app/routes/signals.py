from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.signal import Signal
from app.schemas.signal import SignalResponse, SignalsResponse

router = APIRouter()


@router.get("/signals", response_model=SignalsResponse)
def get_signals(db: Session = Depends(get_db)) -> SignalsResponse:
    items = db.scalars(
        select(Signal).order_by(Signal.created_at.desc())
    ).all()
    return SignalsResponse(
        items=[SignalResponse.model_validate(item) for item in items]
    )
