from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies.auth import require_admin
from app.models.alert import Alert
from app.models.portfolio import Portfolio
from app.models.portfolio_snapshot import PortfolioSnapshot
from app.models.position_evaluation import PositionEvaluation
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
from app.services.evaluation_worker import list_failed_position_evaluations
from app.services.evidence import (
    build_evidence,
    create_feedback,
    list_feedback,
    update_settings,
)

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


class FailedPositionItem(BaseModel):
    evaluation_id: UUID
    snapshot_id: UUID
    portfolio_id: UUID
    portfolio_name: str
    symbol: str
    error: str | None
    evaluated_at: datetime
    snapshot_date: date
    snapshot_status: str


class FailedPositionsResponse(BaseModel):
    items: list[FailedPositionItem]


class SnapshotHealthRow(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    portfolio_id: UUID
    portfolio_name: str
    last_snapshot_date: date | None
    last_status: str | None
    last_error: str | None
    failed_count_7d: int
    done_count_7d: int
    partial_count_7d: int


class SnapshotHealthResponse(BaseModel):
    items: list[SnapshotHealthRow]
    alerts_consecutive_failures: int
    digest_failures_7d: int = 0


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


@router.get("/v3/failed-positions", response_model=FailedPositionsResponse)
def admin_failed_positions(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> FailedPositionsResponse:
    rows = list_failed_position_evaluations(db, limit=limit)
    return FailedPositionsResponse(
        items=[
            FailedPositionItem(
                evaluation_id=evaluation.id,
                snapshot_id=snapshot.id,
                portfolio_id=portfolio.id,
                portfolio_name=portfolio.name,
                symbol=evaluation.symbol,
                error=evaluation.error,
                evaluated_at=evaluation.evaluated_at,
                snapshot_date=snapshot.snapshot_date,
                snapshot_status=snapshot.status,
            )
            for evaluation, snapshot, portfolio in rows
        ]
    )


@router.get("/v3/snapshot-health", response_model=SnapshotHealthResponse)
def admin_snapshot_health(db: Session = Depends(get_db)) -> SnapshotHealthResponse:
    portfolios = db.scalars(select(Portfolio).order_by(Portfolio.name.asc())).all()
    items: list[SnapshotHealthRow] = []
    for portfolio in portfolios:
        latest = db.scalar(
            select(PortfolioSnapshot)
            .where(PortfolioSnapshot.portfolio_id == portfolio.id)
            .order_by(
                PortfolioSnapshot.snapshot_date.desc(),
                PortfolioSnapshot.revision.desc(),
            )
            .limit(1)
        )
        # Rough 7-day window by snapshot_date ordering — count recent statuses
        recent = db.scalars(
            select(PortfolioSnapshot)
            .where(PortfolioSnapshot.portfolio_id == portfolio.id)
            .order_by(
                PortfolioSnapshot.snapshot_date.desc(),
                PortfolioSnapshot.revision.desc(),
            )
            .limit(14)
        ).all()
        failed = sum(1 for s in recent if s.status == "failed")
        done = sum(1 for s in recent if s.status == "done")
        partial = sum(1 for s in recent if s.status == "partial")
        items.append(
            SnapshotHealthRow(
                portfolio_id=portfolio.id,
                portfolio_name=portfolio.name,
                last_snapshot_date=latest.snapshot_date if latest else None,
                last_status=latest.status if latest else None,
                last_error=latest.error if latest else None,
                failed_count_7d=failed,
                done_count_7d=done,
                partial_count_7d=partial,
            )
        )

    consecutive_alerts = db.scalar(
        select(func.count())
        .select_from(Alert)
        .where(Alert.subject.like("[portfolio_eval_failure]%"))
    )
    digest_cutoff = datetime.now(timezone.utc) - timedelta(days=7)
    digest_failures = db.scalar(
        select(func.count())
        .select_from(Alert)
        .where(
            Alert.kind == "morning_digest",
            Alert.status == "failed",
            Alert.created_at >= digest_cutoff,
        )
    )
    return SnapshotHealthResponse(
        items=items,
        alerts_consecutive_failures=int(consecutive_alerts or 0),
        digest_failures_7d=int(digest_failures or 0),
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
