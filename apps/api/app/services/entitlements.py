"""Centralized Free / Personal / Investor / Admin entitlements (v3 + legacy v1 plans)."""

from __future__ import annotations

from dataclasses import dataclass

# Canonical v3 plans
PLAN_FREE = "free"
PLAN_PERSONAL = "personal"
PLAN_INVESTOR = "investor"
PLAN_ADMIN = "admin"

# Practical "unlimited" ceilings for admin testing
_UNLIMITED = 1_000_000

# Legacy v1 / beta aliases map onto canonical tiers
LEGACY_PLAN_MAP: dict[str, str] = {
    "free": PLAN_FREE,
    "personal": PLAN_PERSONAL,
    "personal_beta": PLAN_PERSONAL,
    "beta": PLAN_PERSONAL,
    "investor": PLAN_INVESTOR,
    "creator": PLAN_INVESTOR,
    "admin": PLAN_ADMIN,
}


@dataclass(frozen=True)
class Entitlements:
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


_TIER: dict[str, Entitlements] = {
    PLAN_FREE: Entitlements(
        plan=PLAN_FREE,
        max_portfolios=1,
        max_positions_per_portfolio=10,
        daily_manual_refreshes=1,
        email_digest_allowed=False,
        live_agents=False,
        priority_queue=False,
        weight_presets_allowed=False,
        pdf_export_allowed=False,
        week_over_week_allowed=False,
    ),
    PLAN_PERSONAL: Entitlements(
        plan=PLAN_PERSONAL,
        max_portfolios=3,
        max_positions_per_portfolio=50,
        daily_manual_refreshes=3,
        email_digest_allowed=True,
        live_agents=True,
        priority_queue=False,
        weight_presets_allowed=True,
        pdf_export_allowed=False,
        week_over_week_allowed=False,
    ),
    PLAN_INVESTOR: Entitlements(
        plan=PLAN_INVESTOR,
        max_portfolios=10,
        max_positions_per_portfolio=200,
        daily_manual_refreshes=10,
        email_digest_allowed=True,
        live_agents=True,
        priority_queue=True,
        weight_presets_allowed=True,
        pdf_export_allowed=True,
        week_over_week_allowed=True,
    ),
    PLAN_ADMIN: Entitlements(
        plan=PLAN_ADMIN,
        max_portfolios=_UNLIMITED,
        max_positions_per_portfolio=_UNLIMITED,
        daily_manual_refreshes=_UNLIMITED,
        email_digest_allowed=True,
        live_agents=True,
        priority_queue=True,
        weight_presets_allowed=True,
        pdf_export_allowed=True,
        week_over_week_allowed=True,
    ),
}


def normalize_plan(plan: str | None) -> str:
    key = (plan or PLAN_FREE).strip().lower()
    return LEGACY_PLAN_MAP.get(key, PLAN_FREE)


def get_entitlements(
    plan: str | None,
    *,
    role: str | None = None,
) -> Entitlements:
    """Resolve entitlements. Admin role always gets unlimited access for testing."""
    if (role or "").strip().lower() == "admin":
        return _TIER[PLAN_ADMIN]
    return _TIER[normalize_plan(plan)]


def job_priority(
    *,
    plan: str | None,
    email_digest_enabled: bool,
    trigger: str,
    role: str | None = None,
) -> int:
    """Lower number = higher priority. Digest + Investor/Admin run first on nightly."""
    ents = get_entitlements(plan, role=role)
    if trigger == "manual_refresh":
        base = 40 if ents.priority_queue else 50
    elif trigger == "position_added":
        base = 60
    else:  # nightly
        base = 100

    if email_digest_enabled and ents.email_digest_allowed:
        base -= 50
    if ents.priority_queue:
        base -= 20
    elif ents.plan == PLAN_PERSONAL:
        base -= 10
    return max(1, base)
