from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

import httpx
from pydantic import BaseModel, Field

FINNHUB_BASE_URL = "https://finnhub.io/api/v1"
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SEED_FILE = DATA_DIR / "fundamentals_seed.json"

FundamentalsSource = Literal["seed", "finnhub"]


class FundamentalsSnapshot(BaseModel):
    symbol: str
    source: FundamentalsSource = "seed"
    earnings_date: date | None = None
    revenue_growth_pct: float | None = None
    eps_growth_pct: float | None = None
    gross_margin_pct: float | None = None
    operating_margin_pct: float | None = None
    debt_to_equity: float | None = None
    current_ratio: float | None = None
    pe_ratio: float | None = None
    free_cash_flow_margin_pct: float | None = None
    as_of_date: date = Field(default_factory=lambda: date.today())

    def metrics_dict(self) -> dict:
        return {
            "revenue_growth_pct": self.revenue_growth_pct,
            "eps_growth_pct": self.eps_growth_pct,
            "gross_margin_pct": self.gross_margin_pct,
            "operating_margin_pct": self.operating_margin_pct,
            "debt_to_equity": self.debt_to_equity,
            "current_ratio": self.current_ratio,
            "pe_ratio": self.pe_ratio,
            "free_cash_flow_margin_pct": self.free_cash_flow_margin_pct,
            "as_of_date": self.as_of_date.isoformat(),
        }


def _load_seed() -> dict[str, FundamentalsSnapshot]:
    if not SEED_FILE.exists():
        return {}
    raw = json.loads(SEED_FILE.read_text(encoding="utf-8"))
    result: dict[str, FundamentalsSnapshot] = {}
    for item in raw:
        if not isinstance(item, dict):
            continue
        symbol = str(item.get("symbol", "")).upper()
        if not symbol:
            continue
        result[symbol] = FundamentalsSnapshot(
            symbol=symbol,
            source="seed",
            earnings_date=(
                date.fromisoformat(item["earnings_date"])
                if item.get("earnings_date")
                else None
            ),
            revenue_growth_pct=item.get("revenue_growth_pct"),
            eps_growth_pct=item.get("eps_growth_pct"),
            gross_margin_pct=item.get("gross_margin_pct"),
            operating_margin_pct=item.get("operating_margin_pct"),
            debt_to_equity=item.get("debt_to_equity"),
            current_ratio=item.get("current_ratio"),
            pe_ratio=item.get("pe_ratio"),
            free_cash_flow_margin_pct=item.get("free_cash_flow_margin_pct"),
            as_of_date=date.fromisoformat(item.get("as_of_date", date.today().isoformat())),
        )
    return result


def _metric_value(metrics: dict, *keys: str) -> float | None:
    for key in keys:
        value = metrics.get(key)
        if value is not None:
            try:
                return float(value)
            except (TypeError, ValueError):
                continue
    return None


def _fetch_finnhub_metrics(symbol: str, api_key: str) -> dict | None:
    try:
        response = httpx.get(
            f"{FINNHUB_BASE_URL}/stock/metric",
            params={"symbol": symbol.upper(), "metric": "all", "token": api_key},
            timeout=15.0,
        )
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError):
        return None
    if not isinstance(payload, dict):
        return None
    metric = payload.get("metric")
    return metric if isinstance(metric, dict) else None


def _fetch_finnhub_earnings_date(
    symbol: str,
    reference_time: datetime,
    api_key: str,
    *,
    days_ahead: int = 90,
) -> date | None:
    if reference_time.tzinfo is None:
        reference_time = reference_time.replace(tzinfo=timezone.utc)
    start = reference_time.date()
    end = start + timedelta(days=days_ahead)
    try:
        response = httpx.get(
            f"{FINNHUB_BASE_URL}/calendar/earnings",
            params={
                "from": start.isoformat(),
                "to": end.isoformat(),
                "symbol": symbol.upper(),
                "token": api_key,
            },
            timeout=15.0,
        )
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError):
        return None
    if not isinstance(payload, dict):
        return None
    calendar = payload.get("earningsCalendar")
    if not isinstance(calendar, list):
        return None
    upcoming: list[date] = []
    for item in calendar:
        if not isinstance(item, dict):
            continue
        date_str = item.get("date") or item.get("period")
        if not date_str:
            continue
        try:
            event_date = date.fromisoformat(str(date_str)[:10])
        except ValueError:
            continue
        if event_date >= start:
            upcoming.append(event_date)
    return min(upcoming) if upcoming else None


def _from_finnhub(
    symbol: str,
    reference_time: datetime,
    api_key: str,
) -> FundamentalsSnapshot | None:
    metrics = _fetch_finnhub_metrics(symbol, api_key)
    if not metrics:
        return None
    earnings_date = _fetch_finnhub_earnings_date(symbol, reference_time, api_key)
    return FundamentalsSnapshot(
        symbol=symbol.upper(),
        source="finnhub",
        earnings_date=earnings_date,
        revenue_growth_pct=_metric_value(
            metrics, "revenueGrowthTTMYoy", "revenueGrowth3Y", "revenueGrowth5Y"
        ),
        eps_growth_pct=_metric_value(
            metrics, "epsGrowthTTMYoy", "epsGrowth3Y", "epsGrowth5Y"
        ),
        gross_margin_pct=_metric_value(metrics, "grossMarginTTM", "grossMarginAnnual"),
        operating_margin_pct=_metric_value(
            metrics, "operatingMarginTTM", "operatingMarginAnnual"
        ),
        debt_to_equity=_metric_value(metrics, "totalDebt/totalEquityAnnual", "debtEquityRatioAnnual"),
        current_ratio=_metric_value(metrics, "currentRatioAnnual", "currentRatioQuarterly"),
        pe_ratio=_metric_value(metrics, "peNormalizedAnnual", "peTTM", "peBasicExclExtraTTM"),
        free_cash_flow_margin_pct=_metric_value(
            metrics, "fcfMargin", "freeCashFlowPerShareAnnual"
        ),
        as_of_date=reference_time.date(),
    )


def hours_until_earnings(reference_time: datetime, earnings_date: date) -> float:
    if reference_time.tzinfo is None:
        reference_time = reference_time.replace(tzinfo=timezone.utc)
    earnings_dt = datetime.combine(
        earnings_date,
        datetime.min.time(),
        tzinfo=timezone.utc,
    )
    return (earnings_dt - reference_time).total_seconds() / 3600


def fetch_fundamentals(
    symbol: str,
    reference_time: datetime,
    *,
    finnhub_api_key: str = "",
) -> FundamentalsSnapshot | None:
    symbol = symbol.upper()
    seed_data = _load_seed()

    finnhub_snapshot: FundamentalsSnapshot | None = None
    if finnhub_api_key.strip():
        finnhub_snapshot = _from_finnhub(symbol, reference_time, finnhub_api_key.strip())

    seed_snapshot = seed_data.get(symbol)

    if finnhub_snapshot is not None:
        if finnhub_snapshot.earnings_date is None and seed_snapshot is not None:
            finnhub_snapshot.earnings_date = seed_snapshot.earnings_date
        return finnhub_snapshot

    return seed_snapshot
