"""On-demand refresh quota tracking (ET calendar day)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.refresh_quota import RefreshQuota
from app.services.entitlements import get_entitlements
from app.services.portfolio_evaluator import et_today


@dataclass(frozen=True)
class QuotaStatus:
    allowed: bool
    used: int
    limit: int
    remaining: int
    quota_date: date


def get_quota_status(
    db: Session,
    *,
    user_id: uuid.UUID,
    plan: str | None,
    role: str | None = None,
    quota_date: date | None = None,
) -> QuotaStatus:
    day = quota_date or et_today()
    ents = get_entitlements(plan, role=role)
    row = db.scalar(
        select(RefreshQuota).where(
            RefreshQuota.user_id == user_id,
            RefreshQuota.quota_date == day,
        )
    )
    used = int(row.manual_refresh_count) if row else 0
    limit = ents.daily_manual_refreshes
    remaining = max(0, limit - used)
    return QuotaStatus(
        allowed=used < limit,
        used=used,
        limit=limit,
        remaining=remaining,
        quota_date=day,
    )


def consume_manual_refresh(
    db: Session,
    *,
    user_id: uuid.UUID,
    plan: str | None,
    role: str | None = None,
    quota_date: date | None = None,
) -> QuotaStatus:
    """Increment today's manual refresh count. Raises QuotaExceeded if over limit."""
    day = quota_date or et_today()
    status = get_quota_status(
        db, user_id=user_id, plan=plan, role=role, quota_date=day
    )
    if not status.allowed:
        raise QuotaExceeded(status)

    row = db.scalar(
        select(RefreshQuota).where(
            RefreshQuota.user_id == user_id,
            RefreshQuota.quota_date == day,
        )
    )
    if row is None:
        row = RefreshQuota(
            user_id=user_id, quota_date=day, manual_refresh_count=0
        )
        db.add(row)
        db.flush()
    row.manual_refresh_count = int(row.manual_refresh_count) + 1
    db.flush()
    return get_quota_status(
        db, user_id=user_id, plan=plan, role=role, quota_date=day
    )


class QuotaExceeded(Exception):
    def __init__(self, status: QuotaStatus):
        self.status = status
        super().__init__(
            f"Daily refresh quota exceeded ({status.used}/{status.limit})"
        )
