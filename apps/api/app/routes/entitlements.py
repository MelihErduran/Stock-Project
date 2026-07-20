"""Current user's plan entitlements + refresh quota (for UI gates)."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.services.entitlements import get_entitlements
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
    refresh_used: int
    refresh_limit: int
    refresh_remaining: int
    quota_date: date


@router.get("/me/entitlements", response_model=EntitlementsResponse)
def my_entitlements(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EntitlementsResponse:
    ents = get_entitlements(user.plan)
    quota = get_quota_status(db, user_id=user.id, plan=user.plan)
    return EntitlementsResponse(
        plan=ents.plan,
        max_portfolios=ents.max_portfolios,
        max_positions_per_portfolio=ents.max_positions_per_portfolio,
        daily_manual_refreshes=ents.daily_manual_refreshes,
        email_digest_allowed=ents.email_digest_allowed,
        live_agents=ents.live_agents,
        priority_queue=ents.priority_queue,
        weight_presets_allowed=ents.weight_presets_allowed,
        refresh_used=quota.used,
        refresh_limit=quota.limit,
        refresh_remaining=max(0, quota.limit - quota.used),
        quota_date=quota.quota_date,
    )
