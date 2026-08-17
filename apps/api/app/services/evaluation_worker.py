"""PostgreSQL-backed evaluation worker with SKIP LOCKED claiming."""

from __future__ import annotations

import logging
import time
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models.evaluation_job import EvaluationJob
from app.models.portfolio import Portfolio
from app.models.portfolio_snapshot import PortfolioSnapshot
from app.models.position_evaluation import PositionEvaluation
from app.models.user import User
from app.services.portfolio_evaluator import process_evaluation_job

logger = logging.getLogger(__name__)

DEFAULT_MAX_ATTEMPTS = 3
DEFAULT_STALE_MINUTES = 30
DEFAULT_POLL_SECONDS = 2.0


def recover_stale_jobs(
    db: Session,
    *,
    stale_after_minutes: int = DEFAULT_STALE_MINUTES,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
) -> int:
    """Re-queue or fail jobs stuck in running longer than the stale window."""
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=stale_after_minutes)
    stale = db.scalars(
        select(EvaluationJob).where(
            EvaluationJob.status == "running",
            EvaluationJob.started_at.is_not(None),
            EvaluationJob.started_at < cutoff,
        )
    ).all()
    recovered = 0
    for job in stale:
        if job.attempts >= max_attempts:
            job.status = "failed"
            job.error = job.error or "stale job exceeded max attempts"
            job.finished_at = datetime.now(timezone.utc)
            snapshot = db.get(PortfolioSnapshot, job.snapshot_id)
            if snapshot is not None and snapshot.status == "running":
                snapshot.status = "failed"
                snapshot.phase = "done"
                snapshot.error = snapshot.error or "evaluation job timed out"
        else:
            job.status = "queued"
            job.started_at = None
            job.error = "requeued after stale running state"
            recovered += 1
        logger.warning(
            "recovered stale job %s (attempts=%s status=%s)",
            job.id,
            job.attempts,
            job.status,
        )
    if stale:
        db.commit()
    return recovered


def _portfolio_has_running_job(
    db: Session, *, portfolio_id: uuid.UUID, exclude_job_id: uuid.UUID
) -> bool:
    other = db.scalar(
        select(EvaluationJob.id)
        .where(
            EvaluationJob.portfolio_id == portfolio_id,
            EvaluationJob.status == "running",
            EvaluationJob.id != exclude_job_id,
        )
        .limit(1)
    )
    return other is not None


def claim_next_job(
    db: Session,
    *,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
) -> EvaluationJob | None:
    """
    Atomically claim the highest-priority queued job using FOR UPDATE SKIP LOCKED.
    Returns None when the queue is empty or all candidates are blocked by concurrency.
    """
    candidates = db.scalars(
        select(EvaluationJob)
        .where(
            EvaluationJob.status == "queued",
            EvaluationJob.attempts < max_attempts,
        )
        .order_by(EvaluationJob.priority.asc(), EvaluationJob.created_at.asc())
        .limit(20)
        .with_for_update(skip_locked=True)
    ).all()

    for job in candidates:
        if _portfolio_has_running_job(
            db, portfolio_id=job.portfolio_id, exclude_job_id=job.id
        ):
            continue
        job.status = "running"
        job.started_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(job)
        return job

    db.rollback()
    return None


def process_claimed_job(
    db: Session,
    job_id: uuid.UUID,
    *,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
) -> PortfolioSnapshot | None:
    """Run process_evaluation_job or broker sync; requeue while attempts remain."""
    job = db.get(EvaluationJob, job_id)
    if job is not None and job.trigger == "broker_sync":
        return _process_broker_sync_job(db, job, max_attempts=max_attempts)

    try:
        snapshot = process_evaluation_job(db, job_id)
        return snapshot
    except Exception as exc:
        logger.exception("worker failed processing job %s", job_id)
        job = db.get(EvaluationJob, job_id)
        if job is None:
            return None
        if job.attempts < max_attempts:
            job.status = "queued"
            job.started_at = None
            job.error = f"retry after error: {exc}"
            job.finished_at = None
        else:
            job.status = "failed"
            job.error = str(exc)
            job.finished_at = datetime.now(timezone.utc)
            snapshot = db.get(PortfolioSnapshot, job.snapshot_id)
            if snapshot is not None and snapshot.status == "running":
                snapshot.status = "failed"
                snapshot.phase = "done"
                snapshot.error = str(exc)
        db.commit()
        return None


def _process_broker_sync_job(
    db: Session,
    job: EvaluationJob,
    *,
    max_attempts: int,
) -> PortfolioSnapshot | None:
    from app.models.broker_connection import BrokerConnection
    from app.services.broker_sync import sync_connection
    from app.services.broker_sync_enqueue import connection_id_from_job

    connection_id = connection_id_from_job(job)
    connection = None
    if connection_id is not None:
        connection = db.get(BrokerConnection, connection_id)
    if connection is None:
        connection = db.scalar(
            select(BrokerConnection).where(
                BrokerConnection.portfolio_id == job.portfolio_id,
                BrokerConnection.status.in_(("active", "broken", "pending")),
            )
        )
    try:
        job.attempts = int(job.attempts or 0) + 1
        db.commit()
        if connection is None:
            raise ValueError("no broker connection for broker_sync job")
        sync_connection(db, connection)
        job = db.get(EvaluationJob, job.id)
        if job is not None:
            job.status = "done"
            job.finished_at = datetime.now(timezone.utc)
            job.error = None
            db.commit()
        return db.get(PortfolioSnapshot, job.snapshot_id) if job else None
    except Exception as exc:
        logger.exception("broker_sync job failed %s", job.id)
        job = db.get(EvaluationJob, job.id)
        if job is None:
            return None
        if job.attempts < max_attempts:
            job.status = "queued"
            job.started_at = None
            job.error = f"retry after error: {exc}"
            job.finished_at = None
        else:
            job.status = "failed"
            job.error = str(exc)
            job.finished_at = datetime.now(timezone.utc)
        db.commit()
        return None


def worker_once(
    db: Session,
    *,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    stale_after_minutes: int = DEFAULT_STALE_MINUTES,
) -> bool:
    """Recover stale jobs, claim one, process it. Returns True if work was done."""
    recover_stale_jobs(
        db, stale_after_minutes=stale_after_minutes, max_attempts=max_attempts
    )
    job = claim_next_job(db, max_attempts=max_attempts)
    if job is None:
        return False
    process_claimed_job(db, job.id, max_attempts=max_attempts)
    return True


def run_worker_loop(
    *,
    poll_seconds: float = DEFAULT_POLL_SECONDS,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    stale_after_minutes: int = DEFAULT_STALE_MINUTES,
    max_jobs: int | None = None,
) -> int:
    """Blocking worker loop. Returns number of jobs processed."""
    processed = 0
    logger.info(
        "evaluation worker started (poll=%.1fs max_attempts=%s)",
        poll_seconds,
        max_attempts,
    )
    while max_jobs is None or processed < max_jobs:
        db = SessionLocal()
        try:
            did_work = worker_once(
                db,
                max_attempts=max_attempts,
                stale_after_minutes=stale_after_minutes,
            )
        finally:
            db.close()
        if did_work:
            processed += 1
        else:
            time.sleep(poll_seconds)
    return processed


def maybe_alert_consecutive_failures(db: Session, *, portfolio_id: uuid.UUID) -> None:
    """Create an Alert if the two latest completed snapshots both failed."""
    from app.models.alert import Alert

    rows = db.scalars(
        select(PortfolioSnapshot)
        .where(
            PortfolioSnapshot.portfolio_id == portfolio_id,
            PortfolioSnapshot.status.in_(("failed", "done", "partial")),
        )
        .order_by(
            PortfolioSnapshot.snapshot_date.desc(),
            PortfolioSnapshot.revision.desc(),
        )
        .limit(2)
    ).all()
    if len(rows) < 2:
        return
    if not all(r.status == "failed" for r in rows):
        return

    portfolio = db.get(Portfolio, portfolio_id)
    if portfolio is None:
        return
    user = db.get(User, portfolio.user_id)
    if user is None:
        return

    subject = f"[portfolio_eval_failure] {portfolio.name} — 2 consecutive failures"
    # Deduplicate same-day alerts by subject+recipient pending/sent today
    existing = db.scalar(
        select(Alert)
        .where(
            Alert.recipient == user.email,
            Alert.subject == subject,
        )
        .order_by(Alert.created_at.desc())
        .limit(1)
    )
    if existing is not None:
        return

    db.add(
        Alert(
            signal_run_id=None,
            channel="system",
            recipient=user.email,
            subject=subject,
            body=(
                f"Portfolio '{portfolio.name}' ({portfolio_id}) has two consecutive "
                f"failed evaluations. Latest snapshot error: {rows[0].error or 'n/a'}"
            ),
            status="pending",
        )
    )
    db.commit()


def list_failed_position_evaluations(
    db: Session, *, limit: int = 50
) -> list[tuple[PositionEvaluation, PortfolioSnapshot, Portfolio]]:
    rows = db.execute(
        select(PositionEvaluation, PortfolioSnapshot, Portfolio)
        .join(
            PortfolioSnapshot,
            PositionEvaluation.portfolio_snapshot_id == PortfolioSnapshot.id,
        )
        .join(Portfolio, PortfolioSnapshot.portfolio_id == Portfolio.id)
        .where(PositionEvaluation.status == "failed")
        .order_by(PositionEvaluation.evaluated_at.desc())
        .limit(limit)
    ).all()
    return list(rows)
