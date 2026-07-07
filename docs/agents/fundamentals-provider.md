# SignalOS fundamentals provider — hybrid Finnhub + seed

Day 8 uses a **hybrid** fundamentals source per spec §14.5.

## Sources

| Source | File / API | Role |
|--------|------------|------|
| **Seed** | [`apps/agents/data/fundamentals_seed.json`](../../apps/agents/data/fundamentals_seed.json) | Quarterly metrics + next earnings for MVP tickers |
| **Finnhub** | `GET /stock/metric`, `GET /calendar/earnings` | Live ratios and upcoming earnings when `FINNHUB_API_KEY` is set |

## MVP fields

- Revenue / EPS growth
- Gross and operating margins
- Debt/equity, current ratio, P/E
- Next earnings date
- `as_of_date` — fundamentals are **quarterly**, not daily (spec requirement)

## Earnings risk window

Implemented in [`fundamentals_fetcher.py`](../../apps/agents/agents/fundamentals_fetcher.py) and [`fallback.py`](../../apps/agents/agents/fallback.py):

| Condition | Flag |
|-----------|------|
| Earnings within **48 hours** of signal `bar_time` | `earnings_risk_flag`, `quality_label=earnings_risk_high` |

Configurable via `EARNINGS_RISK_HOURS=48` in `apps/api/.env`.

## Configuration

Uses existing `FINNHUB_API_KEY`. Optional:

```env
EARNINGS_RISK_HOURS=48
```

## Dev tip: force a visible earnings warning

Send a webhook with `bar_time` within 48h of a seeded earnings date. Example for NVDA (seed earnings `2026-08-27`):

```bash
SECRET="$(grep -E '^TRADINGVIEW_WEBHOOK_SECRET=' apps/api/.env | cut -d= -f2- | tr -d "\"'" | head -1)"

curl -fsS -X POST "http://localhost:8000/webhooks/tradingview?secret=${SECRET}" \
  -H "Content-Type: application/json" \
  -d '{
    "symbol": "NVDA",
    "timeframe": "1D",
    "signal": "bullish",
    "technical_score": 78,
    "trend_score": 1,
    "momentum_score": 1,
    "volume_score": 1,
    "relative_volume": 2.4,
    "atr": 12.5,
    "bar_time": "2026-08-26T12:00:00Z"
  }'
```

Or use AAPL with `bar_time` near `2026-07-31` (seed earnings date).

## Deferred

- Sector-specific metric weighting (student research task)
- Full risk agent confidence caps (Day 9)
