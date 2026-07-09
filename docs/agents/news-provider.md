# SignalOS news provider — Finnhub

SignalOS Day 6 uses [Finnhub](https://finnhub.io/) for ticker-specific company news.

## Why Finnhub

- **Ticker-scoped** `company-news` endpoint (better than generic headline APIs)
- Article **URLs** for source links on the signal detail page
- Free tier sufficient for local dev and hackathon demos
- Simple REST API with `httpx` (no heavy SDK)

## Setup

1. Register at https://finnhub.io/register
2. Copy your API key into `apps/api/.env`:

   ```env
   FINNHUB_API_KEY=your-key-here
   ```

3. Restart the API: `./signal stop && ./signal start`

## Freshness rule (spec §14.3)

Implemented in [`apps/agents/agents/news_fetcher.py`](../../apps/agents/agents/news_fetcher.py):

- Prefer articles from the last **72 hours** (relative to signal `bar_time` in backtests)
- Keep older articles only when headline/summary matches catalyst keywords (earnings, FDA, lawsuit, merger, etc.)
- Exclude articles published **after** `bar_time` (point-in-time replay)
- Cap at **10 articles** per signal run (token budget for LLM)

### Historical backtests

Finnhub free tier company news is limited to roughly **one year** of history. For older `bar_time` values the fetcher falls back in order:

1. Finnhub API (when data exists)
2. Disk cache at `.signal/news_cache/{SYMBOL}/{from}_{to}.json` (auto-populated on successful Finnhub fetches)
3. Seed archive at [`apps/agents/data/news_seed.json`](../../apps/agents/data/news_seed.json)

Recent live fetches are cached automatically so re-runs and nearby backtest dates can reuse real headlines.

## Limits

- Free tier: 60 API calls/minute — adequate for webhook-driven signals
- No caching in Day 6; each webhook fetches fresh news

## Alternatives considered

| Provider | Why not MVP |
|----------|-------------|
| NewsAPI | Weak ticker filtering |
| FMP | Similar to Finnhub; either works |
| GDELT | Overkill for Day 6 |

See also [docs/spec.md](../spec.md) §14.3.
