from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Sequence

from sqlalchemy.orm import Session

from app.models.portfolio_snapshot import PortfolioSnapshot
from app.models.position import Position
from app.models.position_evaluation import PositionEvaluation
from app.services.sector_metadata import (
    UNKNOWN_SECTOR,
    SectorInfo,
    resolve_sector_metadata,
)

TOP1_FLAG_PCT = Decimal("25")
TOP3_FLAG_PCT = Decimal("60")
SECTOR_FLAG_PCT = Decimal("40")
FED_SENSITIVE_FLAG_PCT = Decimal("50")
EARNINGS_COUNT_FLAG = 3
EARNINGS_WEIGHT_FLAG_PCT = Decimal("30")
MEGA_TECH_FLAG_PCT = Decimal("40")
ENERGY_CORR_FLAG_PCT = Decimal("40")
EARNINGS_WINDOW_DAYS = 7

MEGA_CAP_TECH = frozenset(
    {
        "NVDA",
        "AAPL",
        "MSFT",
        "GOOGL",
        "GOOG",
        "META",
        "AMZN",
        "AVGO",
        "AMD",
        "TSLA",
    }
)

ZERO = Decimal("0")
HUNDRED = Decimal("100")


@dataclass(frozen=True)
class PositionMetricInput:
    symbol: str
    shares: Decimal
    cost_basis_per_share: Decimal
    current_price: Decimal | None
    day_change_pct: Decimal | None
    sector: str
    industry: str | None
    macro_tag: str
    earnings_date: date | None
    event_risk_high: bool


def _money(value: Decimal) -> float:
    return float(round(value, 2))


def _pct(value: Decimal) -> float:
    return float(round(value, 4))


def _dec(value: Decimal | float | int | None) -> Decimal | None:
    if value is None:
        return None
    return value if isinstance(value, Decimal) else Decimal(str(value))


def _parse_earnings_date(fundamentals_json: dict | None) -> date | None:
    if not fundamentals_json:
        return None
    raw = fundamentals_json.get("earnings_date")
    if not raw:
        return None
    try:
        return date.fromisoformat(str(raw)[:10])
    except ValueError:
        return None


def _has_event_risk_high(macro_json: dict | None) -> bool:
    if not macro_json:
        return False
    return str(macro_json.get("regime_label") or "") == "event_risk_high"


def compute_portfolio_metrics(
    positions: Sequence[PositionMetricInput],
    *,
    snapshot_date: date,
) -> dict[str, Any]:
    """Deterministic §10.1 portfolio metrics from priced positions."""
    priced: list[tuple[PositionMetricInput, Decimal, Decimal, Decimal | None]] = []
    for pos in positions:
        price = _dec(pos.current_price)
        if price is None or price <= 0:
            continue
        shares = Decimal(pos.shares)
        value = shares * price
        day_change = _dec(pos.day_change_pct)
        day_pnl: Decimal | None = None
        if day_change is not None:
            # vs previous close: prev = price / (1 + pct/100)
            denom = HUNDRED + day_change
            if denom != 0:
                prev_price = price * HUNDRED / denom
                day_pnl = shares * (price - prev_price)
        priced.append((pos, shares, value, day_pnl))

    total_value = sum((v for _, _, v, _ in priced), ZERO)
    day_pnl_total = sum((d for _, _, _, d in priced if d is not None), ZERO)
    has_any_day = any(d is not None for _, _, _, d in priced)

    cost_total = ZERO
    unrealized_total = ZERO
    for pos, shares, value, _ in priced:
        cost = shares * Decimal(pos.cost_basis_per_share)
        cost_total += cost
        unrealized_total += value - cost

    day_pnl_pct = (
        (day_pnl_total / (total_value - day_pnl_total) * HUNDRED)
        if has_any_day and total_value > day_pnl_total and (total_value - day_pnl_total) > 0
        else (ZERO if has_any_day and total_value == 0 else None)
    )
    if has_any_day and total_value > 0 and day_pnl_pct is None:
        # Fallback when prior close sum is non-positive
        day_pnl_pct = (day_pnl_total / total_value) * HUNDRED if total_value else ZERO

    unrealized_pct = (
        (unrealized_total / cost_total * HUNDRED) if cost_total > 0 else None
    )

    position_rows: list[dict[str, Any]] = []
    weights: list[Decimal] = []
    for pos, shares, value, day_pnl in priced:
        weight = (value / total_value * HUNDRED) if total_value > 0 else ZERO
        weights.append(weight)
        position_rows.append(
            {
                "symbol": pos.symbol,
                "shares": float(shares),
                "price": _money(Decimal(pos.current_price or 0)),
                "value": _money(value),
                "weight_pct": _pct(weight),
                "day_pnl": _money(day_pnl) if day_pnl is not None else None,
                "day_change_pct": _pct(Decimal(pos.day_change_pct))
                if pos.day_change_pct is not None
                else None,
                "cost_basis": _money(shares * Decimal(pos.cost_basis_per_share)),
                "unrealized_pnl": _money(value - shares * Decimal(pos.cost_basis_per_share)),
                "sector": pos.sector,
                "industry": pos.industry,
                "macro_tag": pos.macro_tag,
            }
        )
    position_rows.sort(key=lambda r: r["weight_pct"], reverse=True)

    sorted_weights = sorted(weights, reverse=True)
    top1 = sorted_weights[0] if sorted_weights else ZERO
    top3 = sum(sorted_weights[:3], ZERO)
    top5 = sum(sorted_weights[:5], ZERO)
    herfindahl = sum((w / HUNDRED) ** 2 for w in weights)

    # Sector exposure: Unknown excluded from sector % denominator
    known_value = ZERO
    unknown_value = ZERO
    sector_values: dict[str, Decimal] = {}
    macro_values: dict[str, Decimal] = {
        "fed_sensitive": ZERO,
        "defensive": ZERO,
        "cyclical": ZERO,
        "commodity": ZERO,
        "other": ZERO,
    }
    mega_tech_value = ZERO
    energy_value = ZERO

    for pos, _, value, _ in priced:
        tag = pos.macro_tag if pos.macro_tag in macro_values else "other"
        macro_values[tag] += value
        if pos.symbol.upper() in MEGA_CAP_TECH:
            mega_tech_value += value
        if pos.sector == UNKNOWN_SECTOR or not pos.sector:
            unknown_value += value
            continue
        known_value += value
        sector_values[pos.sector] = sector_values.get(pos.sector, ZERO) + value
        if pos.sector == "Energy":
            energy_value += value

    sector_exposure = {
        name: _pct(val / known_value * HUNDRED)
        for name, val in sorted(sector_values.items(), key=lambda kv: kv[1], reverse=True)
    }
    unknown_weight_pct = (
        _pct(unknown_value / total_value * HUNDRED) if total_value > 0 else 0.0
    )
    sector_footnote = None
    if unknown_value > 0 and total_value > 0:
        sector_footnote = (
            f"{unknown_weight_pct}% of portfolio value has unknown sector "
            "and is excluded from sector percentages."
        )

    macro_exposure = {
        tag: _pct(val / total_value * HUNDRED) if total_value > 0 else 0.0
        for tag, val in macro_values.items()
    }

    earnings_end = snapshot_date + timedelta(days=EARNINGS_WINDOW_DAYS)
    earnings_symbols: list[str] = []
    earnings_value = ZERO
    for pos, _, value, _ in priced:
        if pos.earnings_date is None:
            continue
        if snapshot_date <= pos.earnings_date <= earnings_end:
            earnings_symbols.append(pos.symbol)
            earnings_value += value
    earnings_weight = (
        earnings_value / total_value * HUNDRED if total_value > 0 else ZERO
    )

    flags: list[str] = []
    if top1 > TOP1_FLAG_PCT:
        flags.append("concentration_top1")
    if top3 > TOP3_FLAG_PCT:
        flags.append("concentration_top3")

    for sector_name, sector_pct in sector_exposure.items():
        if Decimal(str(sector_pct)) > SECTOR_FLAG_PCT:
            flags.append(f"sector_{sector_name.replace(' ', '_')}")

    fed_pct = Decimal(str(macro_exposure.get("fed_sensitive", 0.0)))
    any_event_risk = any(pos.event_risk_high for pos, _, _, _ in priced)
    if any_event_risk and fed_pct > FED_SENSITIVE_FLAG_PCT:
        flags.append("macro_fed_sensitive_event_risk")

    if (
        len(earnings_symbols) >= EARNINGS_COUNT_FLAG
        or earnings_weight > EARNINGS_WEIGHT_FLAG_PCT
    ):
        flags.append("earnings_cluster")

    mega_pct = mega_tech_value / total_value * HUNDRED if total_value > 0 else ZERO
    if mega_pct > MEGA_TECH_FLAG_PCT:
        flags.append("correlation_mega_cap_tech")

    energy_pct = energy_value / known_value * HUNDRED if known_value > 0 else ZERO
    if energy_pct > ENERGY_CORR_FLAG_PCT:
        flags.append("correlation_energy")

    # Deduplicate while preserving order
    seen: set[str] = set()
    unique_flags: list[str] = []
    for flag in flags:
        if flag not in seen:
            seen.add(flag)
            unique_flags.append(flag)

    return {
        "total_value": _money(total_value),
        "day_pnl": _money(day_pnl_total) if has_any_day else None,
        "day_pnl_pct": _pct(day_pnl_pct) if day_pnl_pct is not None else None,
        "total_unrealized_pnl": _money(unrealized_total),
        "total_unrealized_pct": _pct(unrealized_pct) if unrealized_pct is not None else None,
        "positions": position_rows,
        "concentration": {
            "top1_pct": _pct(top1),
            "top3_pct": _pct(top3),
            "top5_pct": _pct(top5),
            "herfindahl": float(round(herfindahl, 6)),
        },
        "sector_exposure": sector_exposure,
        "sector_unknown_weight_pct": unknown_weight_pct,
        "sector_footnote": sector_footnote,
        "macro_exposure": macro_exposure,
        "earnings_cluster": {
            "count": len(earnings_symbols),
            "weight_pct": _pct(earnings_weight),
            "symbols": earnings_symbols,
            "window_days": EARNINGS_WINDOW_DAYS,
        },
        "flags": unique_flags,
        "as_of": snapshot_date.isoformat(),
    }


def build_metric_inputs(
    *,
    evaluations: Sequence[PositionEvaluation],
    positions_by_id: dict,
    sector_by_symbol: dict[str, SectorInfo],
) -> list[PositionMetricInput]:
    rows: list[PositionMetricInput] = []
    for evaluation in evaluations:
        if evaluation.status != "done":
            continue
        position: Position | None = positions_by_id.get(evaluation.position_id)
        if position is None:
            continue
        info = sector_by_symbol.get(evaluation.symbol.upper())
        rows.append(
            PositionMetricInput(
                symbol=evaluation.symbol.upper(),
                shares=position.shares,
                cost_basis_per_share=position.cost_basis_per_share,
                current_price=evaluation.current_price,
                day_change_pct=evaluation.day_change_pct,
                sector=info.sector if info else UNKNOWN_SECTOR,
                industry=info.industry if info else None,
                macro_tag=info.macro_tag if info else "other",
                earnings_date=_parse_earnings_date(evaluation.fundamentals_json),
                event_risk_high=_has_event_risk_high(evaluation.macro_json),
            )
        )
    return rows


def apply_snapshot_metrics(
    db: Session,
    *,
    snapshot: PortfolioSnapshot,
    positions_by_id: dict,
) -> dict[str, Any]:
    """Resolve sectors, compute metrics, and persist onto the snapshot."""
    sector_by_symbol: dict[str, SectorInfo] = {}
    for evaluation in snapshot.position_evaluations:
        if evaluation.status != "done":
            continue
        sym = evaluation.symbol.upper()
        if sym not in sector_by_symbol:
            sector_by_symbol[sym] = resolve_sector_metadata(db, sym)

    metrics = compute_portfolio_metrics(
        build_metric_inputs(
            evaluations=snapshot.position_evaluations,
            positions_by_id=positions_by_id,
            sector_by_symbol=sector_by_symbol,
        ),
        snapshot_date=snapshot.snapshot_date,
    )
    snapshot.metrics_json = metrics
    snapshot.total_value = (
        Decimal(str(metrics["total_value"])) if metrics.get("total_value") is not None else None
    )
    snapshot.day_pnl = (
        Decimal(str(metrics["day_pnl"])) if metrics.get("day_pnl") is not None else None
    )
    snapshot.day_pnl_pct = (
        Decimal(str(metrics["day_pnl_pct"]))
        if metrics.get("day_pnl_pct") is not None
        else None
    )
    snapshot.total_unrealized_pnl = (
        Decimal(str(metrics["total_unrealized_pnl"]))
        if metrics.get("total_unrealized_pnl") is not None
        else None
    )
    snapshot.total_unrealized_pct = (
        Decimal(str(metrics["total_unrealized_pct"]))
        if metrics.get("total_unrealized_pct") is not None
        else None
    )
    return metrics
