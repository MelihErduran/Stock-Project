from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.alert import Alert
from app.models.signal_run import SignalRun
from app.models.technical_signal import TechnicalSignal
from app.schemas.alert import AlertResponse, AlertsResponse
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


@router.get("/alerts", response_model=AlertsResponse)
def list_alerts(db: Session = Depends(get_db)) -> AlertsResponse:
    alerts = db.scalars(
        select(Alert).order_by(Alert.created_at.desc()).limit(50)
    ).all()

    signal_run_ids = [alert.signal_run_id for alert in alerts if alert.signal_run_id]
    symbols_by_run: dict = {}
    if signal_run_ids:
        runs = db.scalars(
            select(SignalRun).where(SignalRun.id.in_(signal_run_ids))
        ).all()
        symbols_by_run = {run.id: run.symbol for run in runs}

    return AlertsResponse(
        items=[
            AlertResponse.from_alert(
                alert,
                symbol=symbols_by_run.get(alert.signal_run_id)
                if alert.signal_run_id
                else None,
            )
            for alert in alerts
        ]
    )
