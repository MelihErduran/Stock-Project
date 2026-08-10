from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db import SessionLocal, get_db
from app.dependencies.auth import get_current_user
from app.models.portfolio import Portfolio
from app.models.portfolio_snapshot import PortfolioSnapshot
from app.models.position import Position
from app.models.position_evaluation import PositionEvaluation
from app.models.user import User
from app.schemas.snapshot import (
    PositionDetailResponse,
    PositionEvaluationResponse,
    PositionHistoryPoint,
    PositionHistoryResponse,
    RefreshAcceptedResponse,
    SnapshotDetailResponse,
    SnapshotStatusResponse,
    SnapshotSummaryResponse,
)
from app.services.entitlements import get_entitlements
from app.services.morning_digest import preview_morning_digest
from app.services.pdf_brief import PdfRenderError, digest_content_to_pdf
from app.services.portfolio_evaluator import (
    cancel_portfolio_refresh,
    enqueue_portfolio_refresh,
    process_evaluation_job,
)
from app.services.refresh_quota import QuotaExceeded, consume_manual_refresh
from app.services.wow_compare import compare_week_over_week

router = APIRouter(tags=["v3-snapshots"])


class WowPositionDeltaResponse(BaseModel):
    symbol: str
    position_id: UUID | None
    bias_5d_current: str | None
    bias_5d_prior: str | None
    bias_changed: bool
    attention_current: int | None
    attention_prior: int | None


class WowCompareResponse(BaseModel):
    current_snapshot_id: UUID
    prior_snapshot_id: UUID | None
    current_date: str
    prior_date: str | None
    total_value_current: float | None
    total_value_prior: float | None
    total_value_delta: float | None
    total_value_delta_pct: float | None
    day_pnl_current: float | None
    day_pnl_prior: float | None
    verdict_current: str | None
    verdict_prior: str | None
    position_deltas: list[WowPositionDeltaResponse]
    summary: str


def _dec(value) -> float | None:
    if value is None:
        return None
    return float(value)


def _run_evaluation_job(job_id: UUID) -> None:
    db = SessionLocal()
    try:
        process_evaluation_job(db, job_id)
    finally:
        db.close()


def _get_owned_portfolio(
    db: Session, *, portfolio_id: UUID, user_id: UUID, with_positions: bool = False
) -> Portfolio:
    stmt = select(Portfolio).where(
        Portfolio.id == portfolio_id,
        Portfolio.user_id == user_id,
    )
    if with_positions:
        stmt = stmt.options(selectinload(Portfolio.positions))
    portfolio = db.scalar(stmt)
    if portfolio is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    return portfolio


def _get_owned_snapshot(
    db: Session,
    *,
    snapshot_id: UUID,
    user_id: UUID,
    with_evaluations: bool = False,
) -> PortfolioSnapshot:
    stmt = (
        select(PortfolioSnapshot)
        .join(Portfolio, PortfolioSnapshot.portfolio_id == Portfolio.id)
        .where(
            PortfolioSnapshot.id == snapshot_id,
            Portfolio.user_id == user_id,
        )
    )
    if with_evaluations:
        stmt = stmt.options(selectinload(PortfolioSnapshot.position_evaluations))
    snapshot = db.scalar(stmt)
    if snapshot is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    return snapshot


@router.post(
    "/v3/portfolios/{portfolio_id}/refresh",
    response_model=RefreshAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def refresh_portfolio(
    portfolio_id: UUID,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RefreshAcceptedResponse:
    portfolio = _get_owned_portfolio(
        db, portfolio_id=portfolio_id, user_id=user.id, with_positions=True
    )
    try:
        consume_manual_refresh(
            db, user_id=user.id, plan=user.plan, role=user.role
        )
    except QuotaExceeded as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "message": str(exc),
                "used": exc.status.used,
                "limit": exc.status.limit,
                "quota_date": exc.status.quota_date.isoformat(),
            },
        ) from exc

    snapshot, job = enqueue_portfolio_refresh(
        db, portfolio=portfolio, trigger="manual_refresh", plan=user.plan
    )
    # Prefer immediate processing; durable worker recovers if this task never runs.
    background_tasks.add_task(_run_evaluation_job, job.id)
    return RefreshAcceptedResponse(
        snapshot_id=snapshot.id,
        job_id=job.id,
        status="accepted",
    )


@router.get(
    "/v3/portfolios/{portfolio_id}/snapshots",
    response_model=list[SnapshotSummaryResponse],
)
def list_snapshots(
    portfolio_id: UUID,
    limit: int = Query(default=30, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SnapshotSummaryResponse]:
    _get_owned_portfolio(db, portfolio_id=portfolio_id, user_id=user.id)
    rows = db.scalars(
        select(PortfolioSnapshot)
        .where(PortfolioSnapshot.portfolio_id == portfolio_id)
        .order_by(
            PortfolioSnapshot.snapshot_date.desc(),
            PortfolioSnapshot.revision.desc(),
        )
        .limit(limit)
    ).all()
    return [SnapshotSummaryResponse.model_validate(row) for row in rows]


@router.get(
    "/v3/portfolios/{portfolio_id}/brief.pdf",
)
def export_brief_pdf(
    portfolio_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Investor: PDF export of the current morning brief."""
    ents = get_entitlements(user.plan, role=user.role)
    if not ents.pdf_export_allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="PDF brief export requires the Investor plan.",
        )
    portfolio = _get_owned_portfolio(
        db, portfolio_id=portfolio_id, user_id=user.id, with_positions=True
    )
    content = preview_morning_digest(db, portfolio=portfolio)
    if content is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No completed snapshot available to export a brief.",
        )
    try:
        pdf = digest_content_to_pdf(content)
    except PdfRenderError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    filename = f"signalos-brief-{content.local_date.isoformat()}.pdf"
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get(
    "/v3/portfolios/{portfolio_id}/week-over-week",
    response_model=WowCompareResponse,
)
def week_over_week(
    portfolio_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WowCompareResponse:
    """Investor: compare latest snapshot to ~7 days earlier."""
    ents = get_entitlements(user.plan, role=user.role)
    if not ents.week_over_week_allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Week-over-week compare requires the Investor plan.",
        )
    _get_owned_portfolio(db, portfolio_id=portfolio_id, user_id=user.id)
    result = compare_week_over_week(db, portfolio_id=portfolio_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No completed snapshots available for comparison.",
        )
    return WowCompareResponse(
        current_snapshot_id=result.current_snapshot_id,
        prior_snapshot_id=result.prior_snapshot_id,
        current_date=result.current_date.isoformat(),
        prior_date=result.prior_date.isoformat() if result.prior_date else None,
        total_value_current=_dec(result.total_value_current),
        total_value_prior=_dec(result.total_value_prior),
        total_value_delta=_dec(result.total_value_delta),
        total_value_delta_pct=_dec(result.total_value_delta_pct),
        day_pnl_current=_dec(result.day_pnl_current),
        day_pnl_prior=_dec(result.day_pnl_prior),
        verdict_current=result.verdict_current,
        verdict_prior=result.verdict_prior,
        position_deltas=[
            WowPositionDeltaResponse(
                symbol=d.symbol,
                position_id=d.position_id,
                bias_5d_current=d.bias_5d_current,
                bias_5d_prior=d.bias_5d_prior,
                bias_changed=d.bias_changed,
                attention_current=d.attention_current,
                attention_prior=d.attention_prior,
            )
            for d in result.position_deltas
        ],
        summary=result.summary,
    )


@router.get(
    "/v3/portfolios/{portfolio_id}/snapshots/latest",
    response_model=SnapshotDetailResponse,
)
def get_latest_snapshot(
    portfolio_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SnapshotDetailResponse:
    _get_owned_portfolio(db, portfolio_id=portfolio_id, user_id=user.id)
    snapshot = db.scalar(
        select(PortfolioSnapshot)
        .where(PortfolioSnapshot.portfolio_id == portfolio_id)
        .options(selectinload(PortfolioSnapshot.position_evaluations))
        .order_by(
            PortfolioSnapshot.snapshot_date.desc(),
            PortfolioSnapshot.revision.desc(),
        )
        .limit(1)
    )
    if snapshot is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    return SnapshotDetailResponse.model_validate(snapshot)


@router.get(
    "/v3/portfolios/{portfolio_id}/snapshots/{snapshot_id}",
    response_model=SnapshotDetailResponse,
)
def get_snapshot(
    portfolio_id: UUID,
    snapshot_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SnapshotDetailResponse:
    snapshot = _get_owned_snapshot(
        db, snapshot_id=snapshot_id, user_id=user.id, with_evaluations=True
    )
    if snapshot.portfolio_id != portfolio_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    return SnapshotDetailResponse.model_validate(snapshot)


@router.get(
    "/v3/snapshots/{snapshot_id}/status",
    response_model=SnapshotStatusResponse,
)
def get_snapshot_status(
    snapshot_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SnapshotStatusResponse:
    snapshot = _get_owned_snapshot(db, snapshot_id=snapshot_id, user_id=user.id)
    return SnapshotStatusResponse(
        snapshot_id=snapshot.id,
        status=snapshot.status,
        phase=snapshot.phase,
        positions_total=snapshot.positions_total,
        positions_done=snapshot.positions_done,
        cache_hits=snapshot.cache_hits,
        cache_misses=snapshot.cache_misses,
        error=snapshot.error,
        revision=snapshot.revision,
        snapshot_date=snapshot.snapshot_date,
    )


@router.post(
    "/v3/snapshots/{snapshot_id}/cancel",
    response_model=SnapshotStatusResponse,
)
def cancel_snapshot(
    snapshot_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SnapshotStatusResponse:
    snapshot = _get_owned_snapshot(
        db, snapshot_id=snapshot_id, user_id=user.id, with_evaluations=True
    )
    try:
        snapshot = cancel_portfolio_refresh(db, snapshot=snapshot)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    return SnapshotStatusResponse(
        snapshot_id=snapshot.id,
        status=snapshot.status,
        phase=snapshot.phase,
        positions_total=snapshot.positions_total,
        positions_done=snapshot.positions_done,
        cache_hits=snapshot.cache_hits,
        cache_misses=snapshot.cache_misses,
        error=snapshot.error,
        revision=snapshot.revision,
        snapshot_date=snapshot.snapshot_date,
    )


@router.get(
    "/v3/positions/{position_id}",
    response_model=PositionDetailResponse,
)
def get_position_detail(
    position_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PositionDetailResponse:
    row = db.execute(
        select(Position, Portfolio)
        .join(Portfolio, Position.portfolio_id == Portfolio.id)
        .where(Position.id == position_id, Portfolio.user_id == user.id)
    ).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    position, portfolio = row

    evaluation = db.scalar(
        select(PositionEvaluation)
        .join(
            PortfolioSnapshot,
            PositionEvaluation.portfolio_snapshot_id == PortfolioSnapshot.id,
        )
        .where(
            PositionEvaluation.position_id == position_id,
            PositionEvaluation.status == "done",
            PortfolioSnapshot.status.in_(("done", "partial")),
        )
        .order_by(
            PortfolioSnapshot.snapshot_date.desc(),
            PortfolioSnapshot.revision.desc(),
        )
        .limit(1)
    )

    return PositionDetailResponse(
        position_id=position.id,
        portfolio_id=portfolio.id,
        portfolio_name=portfolio.name,
        symbol=position.symbol,
        shares=position.shares,
        cost_basis_per_share=position.cost_basis_per_share,
        acquired_date=position.acquired_date,
        latest_evaluation=(
            PositionEvaluationResponse.model_validate(evaluation)
            if evaluation is not None
            else None
        ),
    )


@router.get(
    "/v3/positions/{position_id}/history",
    response_model=PositionHistoryResponse,
)
def get_position_history(
    position_id: UUID,
    days: int = Query(default=30, ge=1, le=365),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PositionHistoryResponse:
    position = db.scalar(
        select(Position)
        .join(Portfolio, Position.portfolio_id == Portfolio.id)
        .where(Position.id == position_id, Portfolio.user_id == user.id)
    )
    if position is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

    rows = db.execute(
        select(PositionEvaluation, PortfolioSnapshot)
        .join(
            PortfolioSnapshot,
            PositionEvaluation.portfolio_snapshot_id == PortfolioSnapshot.id,
        )
        .where(
            PositionEvaluation.position_id == position_id,
            PositionEvaluation.status == "done",
            PortfolioSnapshot.status.in_(("done", "partial")),
        )
        .order_by(
            PortfolioSnapshot.snapshot_date.desc(),
            PortfolioSnapshot.revision.desc(),
        )
        .limit(days * 3)
    ).all()

    # Keep the latest revision per snapshot_date, then cap to `days` dates.
    seen_dates: set = set()
    items: list[PositionHistoryPoint] = []
    for evaluation, snapshot in rows:
        if snapshot.snapshot_date in seen_dates:
            continue
        seen_dates.add(snapshot.snapshot_date)
        items.append(
            PositionHistoryPoint(
                snapshot_id=snapshot.id,
                snapshot_date=snapshot.snapshot_date,
                revision=snapshot.revision,
                evaluated_at=evaluation.evaluated_at,
                status=evaluation.status,
                bias_1d=evaluation.bias_1d,
                bias_5d=evaluation.bias_5d,
                bias_20d=evaluation.bias_20d,
                attention_score=evaluation.attention_score,
                current_price=evaluation.current_price,
                day_change_pct=evaluation.day_change_pct,
                card_summary=evaluation.card_summary,
                bias_change_5d=evaluation.bias_change_5d,
            )
        )
        if len(items) >= days:
            break

    items.reverse()
    return PositionHistoryResponse(
        position_id=position.id,
        symbol=position.symbol,
        items=items,
    )
