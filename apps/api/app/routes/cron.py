"""HTTP cron triggers for Cloud Scheduler (replaces local crontab on GCP)."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies.cron_auth import verify_cron_secret
from app.services.broker_sync_enqueue import enqueue_daily_broker_syncs
from app.services.evaluation_worker import worker_once
from app.services.morning_digest import run_hourly_digests
from app.services.nightly_enqueue import enqueue_nightly_evaluations

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/internal/cron",
    tags=["cron"],
    dependencies=[Depends(verify_cron_secret)],
)


class CronCountResponse(BaseModel):
    status: str = "ok"
    detail: str


class BrokerSyncEnqueueResponse(CronCountResponse):
    enqueued: int
    skipped_existing: int


class NightlyEnqueueResponse(CronCountResponse):
    enqueued: int
    skipped_existing: int


class WorkerResponse(CronCountResponse):
    processed: bool
    jobs_processed: int = Field(
        description="Number of jobs processed (0 or 1 per request when not looping)",
    )


class DigestHourlyResponse(CronCountResponse):
    sent: int
    skipped: int
    failed: int
    retried: int


@router.post("/broker-sync-enqueue", response_model=BrokerSyncEnqueueResponse)
def cron_broker_sync_enqueue(db: Session = Depends(get_db)) -> BrokerSyncEnqueueResponse:
    result = enqueue_daily_broker_syncs(db)
    logger.info(
        "cron broker-sync-enqueue enqueued=%s skipped=%s",
        result.enqueued,
        result.skipped_existing,
    )
    return BrokerSyncEnqueueResponse(
        detail="broker sync jobs enqueued",
        enqueued=result.enqueued,
        skipped_existing=result.skipped_existing,
    )


@router.post("/nightly-enqueue", response_model=NightlyEnqueueResponse)
def cron_nightly_enqueue(db: Session = Depends(get_db)) -> NightlyEnqueueResponse:
    result = enqueue_nightly_evaluations(db)
    logger.info(
        "cron nightly-enqueue enqueued=%s skipped=%s",
        result.enqueued,
        result.skipped_existing,
    )
    return NightlyEnqueueResponse(
        detail="nightly evaluation jobs enqueued",
        enqueued=result.enqueued,
        skipped_existing=result.skipped_existing,
    )


@router.post("/worker", response_model=WorkerResponse)
def cron_worker(
    db: Session = Depends(get_db),
    max_jobs: int = Query(default=1, ge=1, le=50),
    max_attempts: int = Query(default=3, ge=1, le=10),
    stale_minutes: int = Query(default=30, ge=5, le=120),
) -> WorkerResponse:
    processed_count = 0
    for _ in range(max_jobs):
        did = worker_once(
            db,
            max_attempts=max_attempts,
            stale_after_minutes=stale_minutes,
        )
        if not did:
            break
        processed_count += 1

    logger.info("cron worker processed=%s max_jobs=%s", processed_count, max_jobs)
    return WorkerResponse(
        detail=f"processed {processed_count} job(s)",
        processed=processed_count > 0,
        jobs_processed=processed_count,
    )


@router.post("/digest-hourly", response_model=DigestHourlyResponse)
def cron_digest_hourly(db: Session = Depends(get_db)) -> DigestHourlyResponse:
    result = run_hourly_digests(db)
    logger.info(
        "cron digest-hourly sent=%s skipped=%s failed=%s retried=%s",
        result.sent,
        result.skipped,
        result.failed,
        result.retried,
    )
    return DigestHourlyResponse(
        detail="hourly digests processed",
        sent=result.sent,
        skipped=result.skipped,
        failed=result.failed,
        retried=result.retried,
    )
