from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db import SessionLocal, get_db
from app.dependencies.auth import get_current_user
from app.models.portfolio import Portfolio
from app.models.portfolio_snapshot import PortfolioSnapshot
from app.models.user import User
from app.schemas.snapshot import (
    RefreshAcceptedResponse,
    SnapshotDetailResponse,
    SnapshotStatusResponse,
    SnapshotSummaryResponse,
)
from app.services.portfolio_evaluator import (
    enqueue_portfolio_refresh,
    process_evaluation_job,
)

router = APIRouter(tags=["v3-snapshots"])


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
    snapshot, job = enqueue_portfolio_refresh(
        db, portfolio=portfolio, trigger="manual_refresh"
    )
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
