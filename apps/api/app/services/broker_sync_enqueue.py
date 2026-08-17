"""Enqueue daily broker_sync jobs for active SnapTrade connections."""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.broker_connection import BrokerConnection
from app.models.evaluation_job import EvaluationJob
from app.models.portfolio import Portfolio
from app.models.portfolio_snapshot import PortfolioSnapshot
from app.services.portfolio_evaluator import et_today, next_snapshot_revision

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class BrokerEnqueueResult:
    enqueued: int
    skipped_existing: int
    connection_ids: list[str]


def enqueue_broker_sync(
    db: Session,
    *,
    connection: BrokerConnection,
    idempotency_key: str | None = None,
    priority: int = 50,
) -> EvaluationJob | None:
    """Queue a broker_sync job. Returns existing job when idempotency key hits."""
    if connection.portfolio_id is None:
        raise ValueError("connection has no portfolio_id")
    portfolio = db.get(Portfolio, connection.portfolio_id)
    if portfolio is None:
        raise ValueError(f"portfolio {connection.portfolio_id} not found")

    day = et_today()
    key = idempotency_key or f"broker_sync:{connection.id}:{day.isoformat()}"
    existing = db.scalar(
        select(EvaluationJob).where(EvaluationJob.idempotency_key == key)
    )
    if existing is not None:
        logger.info(
            "broker_sync skip existing key=%s status=%s", key, existing.status
        )
        return existing

    revision = next_snapshot_revision(
        db, portfolio_id=portfolio.id, snapshot_date=day
    )
    snapshot = PortfolioSnapshot(
        portfolio_id=portfolio.id,
        snapshot_date=day,
        revision=revision,
        status="done",
        phase="done",
        positions_total=0,
        positions_done=0,
        metrics_json={"kind": "broker_sync", "connection_id": str(connection.id)},
        evaluated_at=datetime.now(timezone.utc),
    )
    db.add(snapshot)
    db.flush()

    job = EvaluationJob(
        portfolio_id=portfolio.id,
        snapshot_id=snapshot.id,
        trigger="broker_sync",
        status="queued",
        idempotency_key=key,
        priority=priority,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    logger.info(
        "broker_sync enqueued connection=%s job=%s",
        connection.id,
        job.id,
    )
    return job


def connection_id_from_job(job: EvaluationJob) -> uuid.UUID | None:
    """Parse connection id from broker_sync:{connection_id}:{date} keys."""
    parts = (job.idempotency_key or "").split(":")
    if len(parts) >= 2 and parts[0] == "broker_sync":
        try:
            return uuid.UUID(parts[1])
        except ValueError:
            return None
    return None


def enqueue_daily_broker_syncs(
    db: Session,
    *,
    snapshot_date: date | None = None,
) -> BrokerEnqueueResult:
    day = snapshot_date or et_today()
    connections = db.scalars(
        select(BrokerConnection).where(
            BrokerConnection.status == "active",
            BrokerConnection.portfolio_id.is_not(None),
        )
    ).all()

    enqueued = 0
    skipped = 0
    ids: list[str] = []
    for connection in connections:
        key = f"broker_sync:{connection.id}:{day.isoformat()}"
        existing = db.scalar(
            select(EvaluationJob).where(EvaluationJob.idempotency_key == key)
        )
        if existing is not None:
            skipped += 1
            continue
        job = enqueue_broker_sync(
            db,
            connection=connection,
            idempotency_key=key,
            priority=40,
        )
        if job is not None and job.idempotency_key == key:
            # Newly created jobs have attempts==0 and just-committed.
            enqueued += 1
            ids.append(str(connection.id))

    return BrokerEnqueueResult(
        enqueued=enqueued,
        skipped_existing=skipped,
        connection_ids=ids,
    )
