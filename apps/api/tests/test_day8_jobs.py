"""Day 8 — entitlements, quotas, worker claiming, nightly priority."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest

from app.models.evaluation_job import EvaluationJob
from app.models.portfolio import Portfolio
from app.models.portfolio_snapshot import PortfolioSnapshot
from app.models.user import User
from app.services.entitlements import get_entitlements, job_priority, normalize_plan
from app.services.evaluation_worker import (
    claim_next_job,
    process_claimed_job,
    recover_stale_jobs,
)
from app.services.nightly_enqueue import enqueue_nightly_evaluations
from app.services.refresh_quota import (
    QuotaExceeded,
    consume_manual_refresh,
)


def test_normalize_legacy_plans():
    assert normalize_plan("beta") == "personal"
    assert normalize_plan("creator") == "investor"
    assert normalize_plan("personal_beta") == "personal"
    assert normalize_plan("free") == "free"
    assert normalize_plan("admin") == "admin"


def test_entitlement_limits():
    free = get_entitlements("free")
    assert free.max_portfolios == 1
    assert free.max_positions_per_portfolio == 10
    assert free.daily_manual_refreshes == 1
    assert free.email_digest_allowed is False

    personal = get_entitlements("beta")
    assert personal.max_portfolios == 3
    assert personal.daily_manual_refreshes == 3
    assert personal.email_digest_allowed is True

    investor = get_entitlements("investor")
    assert investor.max_positions_per_portfolio == 200
    assert investor.daily_manual_refreshes == 10
    assert investor.priority_queue is True


def test_job_priority_digest_and_investor_first():
    digest_investor = job_priority(
        plan="investor", email_digest_enabled=True, trigger="nightly"
    )
    digest_free = job_priority(
        plan="free", email_digest_enabled=True, trigger="nightly"
    )
    plain_investor = job_priority(
        plan="investor", email_digest_enabled=False, trigger="nightly"
    )
    plain_free = job_priority(
        plan="free", email_digest_enabled=False, trigger="nightly"
    )
    assert digest_investor < digest_free
    assert digest_investor < plain_investor
    assert plain_investor < plain_free


def test_quota_consume_and_exceed():
    user_id = uuid.uuid4()
    day = date(2026, 7, 16)
    row = None

    db = MagicMock()

    def scalar(_stmt):
        return row

    def add(obj):
        nonlocal row
        row = obj
        if not hasattr(obj, "manual_refresh_count") or obj.manual_refresh_count is None:
            obj.manual_refresh_count = 0

    db.scalar.side_effect = scalar
    db.add.side_effect = add
    db.flush.side_effect = lambda: None

    first = consume_manual_refresh(db, user_id=user_id, plan="free", quota_date=day)
    assert first.used == 1
    assert first.remaining == 0
    assert first.allowed is False

    with pytest.raises(QuotaExceeded) as exc_info:
        consume_manual_refresh(db, user_id=user_id, plan="free", quota_date=day)
    assert exc_info.value.status.limit == 1


def test_claim_next_job_skips_portfolio_with_running():
    portfolio_a = uuid.uuid4()
    portfolio_b = uuid.uuid4()
    job_a = EvaluationJob(
        id=uuid.uuid4(),
        portfolio_id=portfolio_a,
        snapshot_id=uuid.uuid4(),
        trigger="nightly",
        status="queued",
        idempotency_key="a",
        priority=10,
        attempts=0,
        created_at=datetime(2026, 7, 16, 10, 0, tzinfo=timezone.utc),
    )
    job_b = EvaluationJob(
        id=uuid.uuid4(),
        portfolio_id=portfolio_b,
        snapshot_id=uuid.uuid4(),
        trigger="nightly",
        status="queued",
        idempotency_key="b",
        priority=20,
        attempts=0,
        created_at=datetime(2026, 7, 16, 10, 1, tzinfo=timezone.utc),
    )

    db = MagicMock()
    db.scalars.return_value.all.return_value = [job_a, job_b]

    # First candidate portfolio_a has a running job → skip; claim job_b
    def scalar(stmt):
        # _portfolio_has_running_job queries EvaluationJob.id
        text = str(stmt)
        if str(portfolio_a) in text or True:
            # Alternate: use call count
            pass
        return None

    calls = {"n": 0}

    def scalar_side_effect(stmt):
        calls["n"] += 1
        # First call: running check for job_a → blocked
        if calls["n"] == 1:
            return uuid.uuid4()
        # Second call: running check for job_b → clear
        return None

    db.scalar.side_effect = scalar_side_effect

    claimed = claim_next_job(db)
    assert claimed is job_b
    assert job_b.status == "running"
    assert job_a.status == "queued"


def test_recover_stale_jobs_requeues():
    job = EvaluationJob(
        id=uuid.uuid4(),
        portfolio_id=uuid.uuid4(),
        snapshot_id=uuid.uuid4(),
        trigger="nightly",
        status="running",
        idempotency_key="stale",
        priority=10,
        attempts=1,
        started_at=datetime.now(timezone.utc) - timedelta(hours=2),
    )
    db = MagicMock()
    db.scalars.return_value.all.return_value = [job]
    db.get.return_value = None

    recovered = recover_stale_jobs(db, stale_after_minutes=30, max_attempts=3)
    assert recovered == 1
    assert job.status == "queued"
    assert job.started_at is None


def test_nightly_enqueue_priority_order_and_idempotency():
    day = date(2026, 7, 16)
    user_free = User(
        id=uuid.uuid4(),
        email="free@ex.com",
        password_hash="x",
        name="Free",
        role="retail_trader",
        plan="free",
    )
    user_inv = User(
        id=uuid.uuid4(),
        email="inv@ex.com",
        password_hash="x",
        name="Inv",
        role="retail_trader",
        plan="investor",
    )
    p_digest = Portfolio(
        id=uuid.uuid4(),
        user_id=user_inv.id,
        name="Digest",
        email_digest_enabled=True,
        positions=[],
    )
    p_digest.user = user_inv
    p_plain = Portfolio(
        id=uuid.uuid4(),
        user_id=user_free.id,
        name="Plain",
        email_digest_enabled=False,
        positions=[],
    )
    p_plain.user = user_free

    db = MagicMock()
    db.scalars.return_value.all.return_value = [p_plain, p_digest]

    # No existing jobs
    db.scalar.return_value = None

    calls: list[dict] = []

    def fake_enqueue(db_arg, **kwargs):
        calls.append(kwargs)
        job = EvaluationJob(
            id=uuid.uuid4(),
            portfolio_id=kwargs["portfolio"].id,
            snapshot_id=uuid.uuid4(),
            trigger="nightly",
            status="queued",
            idempotency_key=kwargs["idempotency_key"],
            priority=kwargs["priority"],
            attempts=0,
        )
        snap = PortfolioSnapshot(
            id=job.snapshot_id,
            portfolio_id=kwargs["portfolio"].id,
            snapshot_date=day,
            revision=1,
            evaluated_at=datetime.now(timezone.utc),
            status="running",
            phase="fetching_prices",
            positions_total=0,
            positions_done=0,
        )
        return snap, job

    with patch(
        "app.services.nightly_enqueue.enqueue_portfolio_refresh",
        side_effect=fake_enqueue,
    ):
        result = enqueue_nightly_evaluations(db, snapshot_date=day)

    assert result.enqueued == 2
    assert result.skipped_existing == 0
    # Digest investor before plain free
    assert calls[0]["portfolio"] is p_digest
    assert calls[0]["priority"] < calls[1]["priority"]

    # Second run: both keys exist → skip
    existing_jobs = {
        calls[0]["idempotency_key"]: EvaluationJob(
            id=uuid.uuid4(),
            portfolio_id=p_digest.id,
            snapshot_id=uuid.uuid4(),
            trigger="nightly",
            status="queued",
            idempotency_key=calls[0]["idempotency_key"],
            priority=1,
            attempts=0,
        ),
        calls[1]["idempotency_key"]: EvaluationJob(
            id=uuid.uuid4(),
            portfolio_id=p_plain.id,
            snapshot_id=uuid.uuid4(),
            trigger="nightly",
            status="done",
            idempotency_key=calls[1]["idempotency_key"],
            priority=100,
            attempts=1,
        ),
    }

    def scalar_existing(stmt):
        # Return based on idempotency — MagicMock can't parse; return any existing
        # Use side_effect list
        return None

    call_n = {"i": 0}
    keys = list(existing_jobs.keys())

    def scalar_by_order(stmt):
        # nightly checks key per portfolio in ranked order: digest then plain
        idx = call_n["i"]
        call_n["i"] += 1
        if idx < len(keys):
            return existing_jobs[keys[idx]]
        return None

    db.scalar.side_effect = scalar_by_order
    with patch(
        "app.services.nightly_enqueue.enqueue_portfolio_refresh",
        side_effect=fake_enqueue,
    ) as enq:
        result2 = enqueue_nightly_evaluations(db, snapshot_date=day)
    assert result2.enqueued == 0
    assert result2.skipped_existing == 2
    enq.assert_not_called()


def test_broker_sync_trigger_routes_to_sync_connection():
    from app.models.broker_connection import BrokerConnection
    from app.models.evaluation_job import JOB_TRIGGERS

    assert "broker_sync" in JOB_TRIGGERS

    connection_id = uuid.uuid4()
    portfolio_id = uuid.uuid4()
    job = EvaluationJob(
        id=uuid.uuid4(),
        portfolio_id=portfolio_id,
        snapshot_id=uuid.uuid4(),
        trigger="broker_sync",
        status="running",
        idempotency_key=f"broker_sync:{connection_id}:2026-08-10",
        priority=40,
        attempts=0,
    )
    connection = BrokerConnection(
        id=connection_id,
        user_id=uuid.uuid4(),
        snaptrade_user_id="u",
        snaptrade_user_secret_enc="enc",
        portfolio_id=portfolio_id,
        status="active",
    )

    db = MagicMock()

    def get_side_effect(model, key):
        if model is EvaluationJob and key == job.id:
            return job
        if model is BrokerConnection and key == connection_id:
            return connection
        if model is PortfolioSnapshot:
            return PortfolioSnapshot(
                id=job.snapshot_id,
                portfolio_id=portfolio_id,
                snapshot_date=date(2026, 8, 10),
                revision=1,
                status="done",
                phase="done",
            )
        return None

    db.get.side_effect = get_side_effect
    db.commit.side_effect = lambda: None

    with patch(
        "app.services.broker_sync.sync_connection",
        return_value={"accepted": 1, "rejected": 0, "warnings": []},
    ) as sync:
        process_claimed_job(db, job.id, max_attempts=3)

    sync.assert_called_once()
    assert job.status == "done"
