"""Week-over-week portfolio snapshot comparison (Investor tier)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.portfolio_snapshot import PortfolioSnapshot
from app.models.position_evaluation import PositionEvaluation


@dataclass(frozen=True)
class PositionWowDelta:
    symbol: str
    position_id: UUID | None
    bias_5d_current: str | None
    bias_5d_prior: str | None
    bias_changed: bool
    attention_current: int | None
    attention_prior: int | None


@dataclass(frozen=True)
class WowCompareResult:
    current_snapshot_id: UUID
    prior_snapshot_id: UUID | None
    current_date: date
    prior_date: date | None
    total_value_current: Decimal | None
    total_value_prior: Decimal | None
    total_value_delta: Decimal | None
    total_value_delta_pct: Decimal | None
    day_pnl_current: Decimal | None
    day_pnl_prior: Decimal | None
    verdict_current: str | None
    verdict_prior: str | None
    position_deltas: list[PositionWowDelta]
    summary: str


def _verdict(snapshot: PortfolioSnapshot) -> str | None:
    payload = snapshot.portfolio_agent_json or {}
    if isinstance(payload, dict):
        value = payload.get("verdict")
        return str(value) if value is not None else None
    return None


def _latest_done_on_or_before(
    db: Session, *, portfolio_id: UUID, on_or_before: date
) -> PortfolioSnapshot | None:
    return db.scalar(
        select(PortfolioSnapshot)
        .where(
            PortfolioSnapshot.portfolio_id == portfolio_id,
            PortfolioSnapshot.status.in_(("done", "partial")),
            PortfolioSnapshot.snapshot_date <= on_or_before,
        )
        .options(selectinload(PortfolioSnapshot.position_evaluations))
        .order_by(
            PortfolioSnapshot.snapshot_date.desc(),
            PortfolioSnapshot.revision.desc(),
        )
        .limit(1)
    )


def _eval_by_symbol(
    evaluations: list[PositionEvaluation],
) -> dict[str, PositionEvaluation]:
    out: dict[str, PositionEvaluation] = {}
    for evaluation in evaluations:
        if evaluation.status != "done":
            continue
        key = (evaluation.symbol or "").upper()
        if key and key not in out:
            out[key] = evaluation
    return out


def compare_week_over_week(
    db: Session,
    *,
    portfolio_id: UUID,
    as_of: date | None = None,
) -> WowCompareResult | None:
    current = _latest_done_on_or_before(
        db,
        portfolio_id=portfolio_id,
        on_or_before=as_of or date.today(),
    )
    if current is None:
        return None

    prior_target = current.snapshot_date - timedelta(days=7)
    prior = _latest_done_on_or_before(
        db, portfolio_id=portfolio_id, on_or_before=prior_target
    )

    if prior is None or prior.id == current.id:
        return WowCompareResult(
            current_snapshot_id=current.id,
            prior_snapshot_id=None,
            current_date=current.snapshot_date,
            prior_date=None,
            total_value_current=current.total_value,
            total_value_prior=None,
            total_value_delta=None,
            total_value_delta_pct=None,
            day_pnl_current=current.day_pnl,
            day_pnl_prior=None,
            verdict_current=_verdict(current),
            verdict_prior=None,
            position_deltas=[],
            summary="Not enough history for a week-over-week comparison yet.",
        )

    value_delta = None
    value_delta_pct = None
    if current.total_value is not None and prior.total_value is not None:
        value_delta = current.total_value - prior.total_value
        if prior.total_value != 0:
            value_delta_pct = (value_delta / prior.total_value) * Decimal("100")

    current_map = _eval_by_symbol(list(current.position_evaluations))
    prior_map = _eval_by_symbol(list(prior.position_evaluations))
    symbols = sorted(set(current_map) | set(prior_map))
    deltas: list[PositionWowDelta] = []
    changed = 0
    for symbol in symbols:
        cur = current_map.get(symbol)
        prev = prior_map.get(symbol)
        bias_cur = cur.bias_5d if cur else None
        bias_prev = prev.bias_5d if prev else None
        bias_changed = bias_cur != bias_prev
        if bias_changed:
            changed += 1
        deltas.append(
            PositionWowDelta(
                symbol=symbol,
                position_id=cur.position_id if cur else (prev.position_id if prev else None),
                bias_5d_current=bias_cur,
                bias_5d_prior=bias_prev,
                bias_changed=bias_changed,
                attention_current=cur.attention_score if cur else None,
                attention_prior=prev.attention_score if prev else None,
            )
        )

    deltas.sort(key=lambda d: (not d.bias_changed, d.symbol))

    if value_delta is not None and value_delta_pct is not None:
        summary = (
            f"Portfolio value moved {value_delta:+.2f} ({value_delta_pct:+.2f}%) "
            f"vs ~1 week ago; {changed} position(s) changed 5d bias."
        )
    else:
        summary = f"{changed} position(s) changed 5d bias vs ~1 week ago."

    return WowCompareResult(
        current_snapshot_id=current.id,
        prior_snapshot_id=prior.id,
        current_date=current.snapshot_date,
        prior_date=prior.snapshot_date,
        total_value_current=current.total_value,
        total_value_prior=prior.total_value,
        total_value_delta=value_delta,
        total_value_delta_pct=value_delta_pct,
        day_pnl_current=current.day_pnl,
        day_pnl_prior=prior.day_pnl,
        verdict_current=_verdict(current),
        verdict_prior=_verdict(prior),
        position_deltas=deltas,
        summary=summary,
    )
