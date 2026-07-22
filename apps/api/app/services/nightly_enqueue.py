"""Nightly 05:30 ET enqueue — digest-enabled + Investor portfolios first."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.evaluation_job import EvaluationJob
from app.models.portfolio import Portfolio
from app.models.user import User
from app.services.entitlements import get_entitlements, job_priority
from app.services.portfolio_evaluator import enqueue_portfolio_refresh, et_today

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class EnqueueResult:
    enqueued: int
    skipped_existing: int
    portfolio_ids: list[str]


def _sort_key(portfolio: Portfolio, user: User) -> tuple[int, int, str]:
    """Ascending: digest first, then investor priority, then name."""
    ents = get_entitlements(user.plan, role=user.role)
    digest_rank = (
        0 if (portfolio.email_digest_enabled and ents.email_digest_allowed) else 1
    )
    plan_rank = 0 if ents.priority_queue else (1 if ents.plan == "personal" else 2)
    return (digest_rank, plan_rank, portfolio.name.lower())


def enqueue_nightly_evaluations(
    db: Session,
    *,
    snapshot_date: date | None = None,
) -> EnqueueResult:
    """
    Enqueue one nightly job per portfolio for the ET evaluation date.

    Idempotent via nightly:{portfolio_id}:{date} keys. Priority favors
    email_digest_enabled portfolios, then Investor-tier users.
    Evaluator uses the latest completed daily bar (yfinance prototype source).
    """
    day = snapshot_date or et_today()
    portfolios = db.scalars(
        select(Portfolio).options(
            selectinload(Portfolio.positions),
            selectinload(Portfolio.user),
        )
    ).all()

    ranked = sorted(
        [(p, p.user) for p in portfolios if p.user is not None],
        key=lambda pair: _sort_key(pair[0], pair[1]),
    )

    enqueued = 0
    skipped = 0
    ids: list[str] = []

    for portfolio, user in ranked:
        key = f"nightly:{portfolio.id}:{day.isoformat()}"
        existing = db.scalar(
            select(EvaluationJob).where(EvaluationJob.idempotency_key == key)
        )
        if existing is not None:
            skipped += 1
            logger.info(
                "nightly skip existing key=%s status=%s", key, existing.status
            )
            continue

        priority = job_priority(
            plan=user.plan,
            email_digest_enabled=bool(portfolio.email_digest_enabled),
            trigger="nightly",
            role=user.role,
        )
        _snapshot, job = enqueue_portfolio_refresh(
            db,
            portfolio=portfolio,
            trigger="nightly",
            priority=priority,
            idempotency_key=key,
            snapshot_date=day,
            plan=user.plan,
        )
        enqueued += 1
        ids.append(str(portfolio.id))
        logger.info(
            "nightly enqueued portfolio=%s priority=%s job=%s",
            portfolio.id,
            priority,
            job.id,
        )

    return EnqueueResult(
        enqueued=enqueued, skipped_existing=skipped, portfolio_ids=ids
    )
