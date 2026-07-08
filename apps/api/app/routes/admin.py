from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies.auth import require_admin
from app.models.alert import Alert
from app.models.signal_run import SignalRun
from app.models.technical_signal import TechnicalSignal
from app.schemas.alert import AlertResponse, AlertsResponse
from app.schemas.evidence import (
    EvidenceResponse,
    EvidenceSettingsResponse,
    EvidenceSettingsUpdate,
    FeedbackCreate,
    FeedbackListResponse,
    FeedbackResponse,
)
from app.schemas.technical_signal import (
    TechnicalSignalResponse,
    TechnicalSignalsResponse,
)
from app.services.evidence import (
    build_evidence,
    create_feedback,
    list_feedback,
    update_settings,
)

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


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


@router.get("/evidence", response_model=EvidenceResponse)
def get_evidence(db: Session = Depends(get_db)) -> EvidenceResponse:
    return build_evidence(db)


@router.patch("/evidence/settings", response_model=EvidenceSettingsResponse)
def patch_evidence_settings(
    payload: EvidenceSettingsUpdate,
    db: Session = Depends(get_db),
) -> EvidenceSettingsResponse:
    return update_settings(
        db,
        active_users=payload.active_users,
        revenue_total=payload.revenue_total,
    )


@router.get("/feedback", response_model=FeedbackListResponse)
def get_feedback(db: Session = Depends(get_db)) -> FeedbackListResponse:
    return FeedbackListResponse(items=list_feedback(db))


@router.post("/feedback", response_model=FeedbackResponse, status_code=201)
def post_feedback(
    payload: FeedbackCreate,
    db: Session = Depends(get_db),
) -> FeedbackResponse:
    return create_feedback(
        db,
        author_name=payload.author_name,
        content=payload.content,
    )
