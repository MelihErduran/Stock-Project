# SignalOS macro calendar — hybrid seed + Finnhub

Day 7 uses a **hybrid** macro event calendar per spec §14.4.

## Sources

| Source | File / API | Role |
|--------|------------|------|
| **Seed** | [`apps/agents/data/macro_calendar_seed.json`](../../apps/agents/data/macro_calendar_seed.json) | 2026 FOMC, CPI, NFP, PCE dates from Fed/BLS schedules |
| **Finnhub** | `GET /calendar/economic` | Live US high/medium-impact releases when `FINNHUB_API_KEY` is set |

Official references:

- [Federal Reserve FOMC calendar](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm)
- [BLS release schedule](https://www.bls.gov/schedule/)

## High-risk windows

Implemented in [`macro_calendar.py`](../../apps/agents/agents/macro_calendar.py) and [`fallback.py`](../../apps/agents/agents/fallback.py):

| Event | Proximity to signal `bar_time` | Regime / flag |
|-------|-------------------------------|---------------|
| FOMC decision | ≤ 24 hours | `event_risk_high` |
| CPI / NFP | ≤ 48 hours | `risk_off`, elevated `risk_flags` |
| Other high-impact | ≤ 48 hours | warning in `risk_flags` |

## Configuration

Uses existing `FINNHUB_API_KEY` from `apps/api/.env`. Optional:

```env
MACRO_LOOKAHEAD_DAYS=14
```

## Dev tip: force a visible warning

To see the macro risk banner on the signal detail page:

1. Send a webhook with `bar_time` within 24h of a seeded FOMC date (e.g. `2026-07-29` for Jul 30 FOMC), or
2. Temporarily add a FOMC seed date tomorrow in `macro_calendar_seed.json`

Restart API after seed edits: `./signal stop && ./signal start`

## Deferred

- Live SPY/QQQ/TLT regime (optional Day 7+ enhancement)
- Sector-specific macro sensitivity (spec student research task)
