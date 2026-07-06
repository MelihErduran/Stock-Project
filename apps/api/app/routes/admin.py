from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.technical_signal import TechnicalSignal
from app.schemas.technical_signal import (
    TechnicalSignalResponse,
    TechnicalSignalsResponse,
)

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/technical-signals", response_model=TechnicalSignalsResponse)
def list_technical_signals(
    db: Session = Depends(get_db),
) -> TechnicalSignalsResponse:
    items = db.scalars(
        select(TechnicalSignal)
        .order_by(TechnicalSignal.received_at.desc())
        .limit(50)
    ).all()
    return TechnicalSignalsResponse(
        items=[TechnicalSignalResponse.model_validate(item) for item in items]
    )
