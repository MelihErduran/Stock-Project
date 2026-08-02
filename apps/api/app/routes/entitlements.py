"""Current user's plan entitlements + refresh quota (for UI gates)."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.services.entitlements import PLAN_ADMIN, get_entitlements
from app.services.refresh_quota import get_quota_status

router = APIRouter(prefix="/v3", tags=["v3-entitlements"])


class EntitlementsResponse(BaseModel):
    plan: str
    max_portfolios: int
    max_positions_per_portfolio: int
    daily_manual_refreshes: int
    email_digest_allowed: bool
    live_agents: bool
    priority_queue: bool
    weight_presets_allowed: bool
    pdf_export_allowed: bool
    week_over_week_allowed: bool
    refresh_used: int
    refresh_limit: int
    refresh_remaining: int
    refresh_unlimited: bool
    quota_date: date


@router.get("/me/entitlements", response_model=EntitlementsResponse)
def my_entitlements(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EntitlementsResponse:
    ents = get_entitlements(user.plan, role=user.role)
    quota = get_quota_status(db, user_id=user.id, plan=user.plan, role=user.role)
    unlimited = ents.plan == PLAN_ADMIN
    return EntitlementsResponse(
        plan=ents.plan,
        max_portfolios=ents.max_portfolios,
        max_positions_per_portfolio=ents.max_positions_per_portfolio,
        daily_manual_refreshes=ents.daily_manual_refreshes,
        email_digest_allowed=ents.email_digest_allowed,
        live_agents=ents.live_agents,
        priority_queue=ents.priority_queue,
        weight_presets_allowed=ents.weight_presets_allowed,
        pdf_export_allowed=ents.pdf_export_allowed,
        week_over_week_allowed=ents.week_over_week_allowed,
        refresh_used=quota.used,
        refresh_limit=quota.limit,
        refresh_remaining=max(0, quota.limit - quota.used),
        refresh_unlimited=unlimited,
        quota_date=quota.quota_date,
    )
