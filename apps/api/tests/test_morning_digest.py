"""Tests for morning digest eligibility, rendering, dedupe, and retry."""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from app.models.alert import Alert
from app.models.portfolio import Portfolio
from app.models.portfolio_snapshot import PortfolioSnapshot
from app.models.position_evaluation import PositionEvaluation
from app.models.user import User
from app.services.morning_digest import (
    DIGEST_COMPLIANCE,
    build_morning_digest,
    digest_local_date,
    is_digest_hour,
    portfolio_local_now,
    retry_failed_digests,
    run_hourly_digests,
    send_digest_for_portfolio,
)


def _user(*, plan: str = "personal") -> User:
    return User(
        id=uuid.uuid4(),
        email="digest@example.com",
        password_hash="hash",
        name="Digest",
        role="retail_trader",
        plan=plan,
        onboarding_completed=True,
        created_at=datetime(2026, 7, 16, 12, 0, tzinfo=timezone.utc),
    )


def _portfolio(
    user: User,
    *,
    tz: str = "America/Los_Angeles",
    hour: int = 7,
    enabled: bool = True,
) -> Portfolio:
    p = Portfolio(
        id=uuid.uuid4(),
        user_id=user.id,
        name="Demo Book",
        timezone=tz,
        weight_preset="balanced",
        email_digest_enabled=enabled,
        email_digest_hour=hour,
    )
    p.user = user
    return p


def _snapshot(portfolio: Portfolio) -> PortfolioSnapshot:
    snap = PortfolioSnapshot(
        id=uuid.uuid4(),
        portfolio_id=portfolio.id,
        snapshot_date=date(2026, 7, 16),
        revision=1,
        status="done",
        phase="done",
        positions_total=2,
        positions_done=2,
        total_value=Decimal("100000.00"),
        day_pnl=Decimal("1250.50"),
        day_pnl_pct=Decimal("1.25"),
        metrics_json={"flags": ["concentration_top1", "earnings_cluster"]},
        portfolio_agent_json={
            "verdict": "attention_needed",
            "headline": "Tech concentration and earnings cluster need attention.",
        },
        evaluated_at=datetime(2026, 7, 16, 10, 0, tzinfo=timezone.utc),
    )
    evals = [
        PositionEvaluation(
            id=uuid.uuid4(),
            portfolio_snapshot_id=snap.id,
            position_id=uuid.uuid4(),
            symbol="NVDA",
            status="done",
            attention_score=8,
            bias_change_5d="bullish → cautious_bullish",
            card_summary="5d bias softened; watch semiconductor news.",
            new_risk_flags=["earnings"],
        ),
        PositionEvaluation(
            id=uuid.uuid4(),
            portfolio_snapshot_id=snap.id,
            position_id=uuid.uuid4(),
            symbol="AAPL",
            status="done",
            attention_score=3,
            card_summary="Quiet session.",
        ),
    ]
    snap.position_evaluations = evals
    return snap


def test_build_morning_digest_content():
    user = _user()
    portfolio = _portfolio(user)
    snap = _snapshot(portfolio)
    content = build_morning_digest(
        portfolio=portfolio,
        snapshot=snap,
        local_date=date(2026, 7, 16),
    )

    assert "Jul 16" in content.subject
    assert "Demo Book" in content.subject
    assert "At a glance" in content.text_body
    assert "NVDA" in content.text_body
    assert DIGEST_COMPLIANCE in content.text_body
    assert "concentration top1" in content.html_body.lower().replace("_", " ")
    assert "Open full report" in content.html_body
    assert content.idempotency_key.startswith("morning_digest:")


def test_is_digest_hour_pacific():
    user = _user()
    portfolio = _portfolio(user, tz="America/Los_Angeles", hour=7)
    # 2026-07-16 14:30 UTC = 07:30 PDT
    now = datetime(2026, 7, 16, 14, 30, tzinfo=timezone.utc)
    assert is_digest_hour(portfolio, now=now) is True
    assert digest_local_date(portfolio, now=now) == date(2026, 7, 16)

    # One hour earlier = 06:30 PDT
    early = datetime(2026, 7, 16, 13, 30, tzinfo=timezone.utc)
    assert is_digest_hour(portfolio, now=early) is False


def test_dst_spring_forward_new_york():
    """America/New_York spring forward 2026-03-08: 2am → 3am."""
    user = _user()
    portfolio = _portfolio(user, tz="America/New_York", hour=7)
    # 11:00 UTC on Mar 8 2026 = 07:00 EDT (after spring forward)
    after = datetime(2026, 3, 8, 11, 0, tzinfo=timezone.utc)
    local = portfolio_local_now(portfolio, now=after)
    assert local.hour == 7
    assert local.dst().total_seconds() != 0
    assert is_digest_hour(portfolio, now=after) is True

    # Day before DST: 12:00 UTC = 07:00 EST
    before = datetime(2026, 3, 7, 12, 0, tzinfo=timezone.utc)
    local_before = portfolio_local_now(portfolio, now=before)
    assert local_before.hour == 7
    assert is_digest_hour(portfolio, now=before) is True


def test_dst_fall_back_new_york():
    """America/New_York fall back 2026-11-01: 2am → 1am."""
    user = _user()
    portfolio = _portfolio(user, tz="America/New_York", hour=7)
    # After fall back: 12:00 UTC = 07:00 EST
    after = datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc)
    local = portfolio_local_now(portfolio, now=after)
    assert local.hour == 7
    assert is_digest_hour(portfolio, now=after) is True


@patch("app.services.morning_digest.et_today", return_value=date(2026, 7, 16))
@patch("app.services.email_alerts.send_email_smtp")
@patch("app.services.email_alerts.is_email_configured", return_value=True)
def test_send_digest_dedupes_sent(
    _configured, mock_send, _et_today
):
    user = _user()
    portfolio = _portfolio(user, hour=7)
    snap = _snapshot(portfolio)
    now = datetime(2026, 7, 16, 14, 30, tzinfo=timezone.utc)

    existing = Alert(
        id=uuid.uuid4(),
        kind="morning_digest",
        portfolio_id=portfolio.id,
        snapshot_id=snap.id,
        idempotency_key=(
            f"morning_digest:{portfolio.id}:{snap.id}:2026-07-16"
        ),
        status="sent",
        attempt_count=1,
        channel="email",
        recipient=user.email,
        subject="sent",
        body="sent",
    )

    db = MagicMock()
    db.scalar.side_effect = [snap, existing]

    alert = send_digest_for_portfolio(
        db, portfolio=portfolio, user=user, now=now
    )
    assert alert is existing
    mock_send.assert_not_called()


@patch("app.services.morning_digest.et_today", return_value=date(2026, 7, 16))
@patch("app.services.email_alerts.send_email_smtp", side_effect=RuntimeError("SMTP down"))
@patch("app.services.email_alerts.is_email_configured", return_value=True)
def test_send_digest_persists_failure(
    _configured, _mock_send, _et_today
):
    user = _user()
    portfolio = _portfolio(user, hour=7)
    snap = _snapshot(portfolio)
    now = datetime(2026, 7, 16, 14, 30, tzinfo=timezone.utc)

    db = MagicMock()
    db.scalar.side_effect = [snap, None]

    alert = send_digest_for_portfolio(
        db, portfolio=portfolio, user=user, now=now
    )
    assert alert is not None
    assert alert.status == "failed"
    assert "SMTP down" in (alert.error_message or "")
    assert alert.attempt_count == 1
    db.commit.assert_called()


@patch("app.services.morning_digest.et_today", return_value=date(2026, 7, 16))
def test_free_plan_skipped(_et_today):
    user = _user(plan="free")
    portfolio = _portfolio(user, hour=7)
    now = datetime(2026, 7, 16, 14, 30, tzinfo=timezone.utc)
    db = MagicMock()
    alert = send_digest_for_portfolio(
        db, portfolio=portfolio, user=user, now=now
    )
    assert alert is None


@patch("app.services.morning_digest._deliver_digest")
def test_retry_failed_once(mock_deliver):
    user = _user()
    portfolio = _portfolio(user)
    snap = _snapshot(portfolio)
    failed = Alert(
        id=uuid.uuid4(),
        kind="morning_digest",
        portfolio_id=portfolio.id,
        snapshot_id=snap.id,
        idempotency_key="k1",
        status="failed",
        attempt_count=1,
        channel="email",
        recipient=user.email,
        subject="x",
        body="y",
        created_at=datetime(2026, 7, 16, 14, 0, tzinfo=timezone.utc),
    )

    db = MagicMock()
    db.scalars.return_value.all.return_value = [failed]
    db.scalar.side_effect = [portfolio, snap]

    count = retry_failed_digests(
        db, now=datetime(2026, 7, 16, 15, 0, tzinfo=timezone.utc)
    )
    assert count == 1
    mock_deliver.assert_called_once()


@patch("app.services.morning_digest.send_digest_for_portfolio")
@patch("app.services.morning_digest.retry_failed_digests", return_value=0)
def test_run_hourly_digests_counts(mock_retry, mock_send):
    user = _user()
    portfolio = _portfolio(user, hour=7)
    sent_alert = Alert(
        id=uuid.uuid4(),
        status="sent",
        channel="email",
        recipient=user.email,
        subject="s",
        body="b",
        attempt_count=1,
    )
    mock_send.return_value = sent_alert

    db = MagicMock()
    db.scalars.return_value.all.return_value = [portfolio]
    now = datetime(2026, 7, 16, 14, 30, tzinfo=timezone.utc)

    result = run_hourly_digests(db, now=now)
    assert result.sent == 1
    assert result.retried == 0
    mock_retry.assert_called_once()
