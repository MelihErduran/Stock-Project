# Backtesting

SignalOS can replay historical daily bars through the **full agent pipeline** (technical → news → macro → fundamentals → risk → fusion) and measure real forward returns at 1, 5, and 20 trading days.

This is for **research and tuning only**. Spec §29: do not advertise returns based only on backtests; compare against forward paper trades and SPY/QQQ.

## Prerequisites

```bash
./signal start   # installs agents + backtest packages into apps/api/.venv
```

### Environment

Backtests read API keys from `apps/api/.env` (the same file the API uses). Shell environment variables override file values.

```bash
# apps/api/.env — pick provider for live backtests
LLM_PROVIDER=grok
XAI_API_KEY=your-xai-key
XAI_MODEL=grok-3-mini

# or Gemini (default)
# LLM_PROVIDER=gemini
# GEMINI_API_KEY=your-gemini-key
# GEMINI_MODEL=gemini-3.5-flash

FINNHUB_API_KEY=your-finnhub-key
NEWS_LOOKBACK_DAYS=7
MACRO_LOOKAHEAD_DAYS=14
EARNINGS_RISK_HOURS=48
```

| Key | Purpose |
|-----|---------|
| `LLM_PROVIDER` | `gemini` (default) or `grok` for **all** live agents including fusion |
| `XAI_API_KEY` | Live agents when `LLM_PROVIDER=grok` |
| `XAI_MODEL` | Grok model (default: `grok-3-mini`) |
| `GEMINI_API_KEY` | Live agents when `LLM_PROVIDER=gemini` |
| `FINNHUB_API_KEY` | Point-in-time news at `bar_time`, macro calendar, fundamentals |
| `GEMINI_MODEL` | Gemini model (default: `gemini-3.5-flash`) |

**News agent needs LLM + articles at `bar_time`:** without a provider key, agents fall back to deterministic logic. Finnhub free tier only includes ~1 year of company news; older backtests use `.signal/news_cache/` (when populated) or `apps/agents/data/news_seed.json`.

## Agent modes

Default mode is **`auto`**: live agents when the configured provider API key is set, otherwise deterministic fallbacks.

| Mode | Flag | Behavior |
|------|------|----------|
| `auto` | *(default)* | Live if provider key is present; else fallback |
| `live` | `--live` | Require provider key; exit with error if missing |
| `fallback` | `--fallback` | Force deterministic agents (reproducible, no API cost) |

Pre-flight when running live:

```
ERROR: Live backtest requires XAI_API_KEY in apps/api/.env   # when LLM_PROVIDER=grok
ERROR: Live backtest requires GEMINI_API_KEY in apps/api/.env
WARN:  FINNHUB_API_KEY missing — news/macro/fundamentals will use seeds/fallbacks
```

**Fusion weights** (`--fusion-*`) apply to **fallback** fusion math and are passed to the **live** fusion LLM prompt when using Grok or Gemini.

## Quick start

### Fallback (no keys required)

```bash
./signal backtest run \
  --symbols NVDA,AAPL,MSFT \
  --from 2023-01-01 \
  --to 2025-06-01 \
  --horizon 5
```

### Top 100 universe (large run)

Use `--universe top100` for the largest S&P 500 names by market cap (`apps/backtest/data/top100.txt`). Start with **fallback** — a full live Grok run can mean thousands of pipeline events and many hours of API time.

```bash
# Smoke test (first 10 events across the universe)
./signal backtest run \
  --universe top100 \
  --from 2025-08-01 \
  --to 2026-07-01 \
  --fallback \
  --max-events 10

# Full fallback backtest (fast, reproducible)
./signal backtest run \
  --universe top100 \
  --from 2025-08-01 \
  --to 2026-07-01 \
  --fallback

# Full live backtest (uses cache on re-run; expect long runtime)
./signal backtest run \
  --universe top100 \
  --from 2025-08-01 \
  --to 2026-07-01 \
  --llm-provider grok
```

### Live agents (Grok)

```bash
# apps/api/.env: LLM_PROVIDER=grok, XAI_API_KEY=...
./signal backtest run \
  --symbols NVDA \
  --from 2024-01-01 \
  --to 2024-06-01 \
  --max-events 3

# Or override on CLI
./signal backtest run --llm-provider grok ...
```

### Live agents (Gemini, auto when keys are set)

```bash
# Smoke test — cap events before a full historical run
./signal backtest run \
  --symbols NVDA \
  --from 2024-01-01 \
  --to 2024-06-01 \
  --max-events 5

# Full live backtest (cached on re-run)
./signal backtest run \
  --symbols NVDA,AAPL,MSFT \
  --from 2023-01-01 \
  --to 2025-06-01
```

### Force a specific mode

```bash
./signal backtest run --live ...       # fail fast without GEMINI_API_KEY
./signal backtest run --fallback ...   # compare against live results
```

## CLI reference

### `backtest run`

| Flag | Default | Description |
|------|---------|-------------|
| `--symbols` | `NVDA,AAPL,MSFT` | Comma-separated tickers |
| `--universe` | — | Built-in list: `top100` (S&P 500 top 100 by market cap) |
| `--symbols-file` | — | Path to ticker list file (one per line or comma-separated) |
| `--from` | `2023-01-01` | Start date (ISO) |
| `--to` | `2025-06-01` | End date (ISO) |
| `--horizon` | `5` | Primary horizon for summary output |
| `--llm-provider` | env default | `gemini` or `grok` for live agents |
| `--live` | — | Require live LLM agents |
| `--fallback` | — | Force fallback agents |
| `--no-cache` | — | Skip disk cache; refresh all pipeline runs |
| `--max-events` | — | Cap events per run (smoke tests) |
| `--llm-delay-ms` | `200` | Delay between uncached live LLM calls |
| `--fusion-technical` | `0.30` | Fallback fusion weight |
| `--fusion-news` | `0.20` | Fallback fusion weight |
| `--fusion-macro` | `0.15` | Fallback fusion weight |
| `--fusion-fundamentals` | `0.15` | Fallback fusion weight |
| `--fusion-risk-penalty` | `0.20` | Fallback fusion weight |
| `--pine-rel-vol-threshold` | `2.0` | Relative volume threshold |
| `--pine-bullish-cutoff` | `60` | Bullish technical score cutoff |
| `--pine-bearish-cutoff` | `40` | Bearish technical score cutoff |

### `backtest tune`

Grid search over fusion weights and Pine thresholds on **in-sample** data; scores **out-of-sample** holdout for validation.

```bash
./signal backtest tune \
  --symbols NVDA,AAPL \
  --from 2023-01-01 \
  --to 2025-06-01 \
  --horizon 5 \
  --metric win_rate_5d \
  --grid fusion_technical=0.25,0.30,0.35 \
  --grid pine_rel_vol_threshold=1.5,2.0,2.5
```

Tune on **fallback** agents by default (fast, cheap). Validate the best config with a live run (`--live` or auto with keys set). Auto-tune with live LLM is intentionally not supported.

## Output

Reports are written to `.signal/backtests/`:

| File | Contents |
|------|----------|
| `backtest_in_sample_*.json` | Full metrics + per-trade outcomes (first 80% of date range) |
| `backtest_in_sample_*.csv` | Trade-level spreadsheet |
| `backtest_out_sample_*.json` | Validation holdout (last 20% of date range) |
| `backtest_out_sample_*.csv` | Out-of-sample trade spreadsheet |
| `cache/*.json` | Serialized pipeline results (live mode) |
| `tune_*.csv` | Ranked parameter combinations |
| `tune_best_*.json` | Best override set (manual review before production) |

JSON reports include `effective_agent_mode` (`live` or `fallback`) and masked API key fields. CSV columns include agent snapshots per trade:

- `agent_mode`, `news_article_count`, `news_summary`
- `macro_regime`, `fundamentals_quality`, `risk_penalty`, `explanation`
- `return_1d`, `return_5d`, `return_20d`

Terminal summary prints agent mode, metrics, benchmark alpha, and cache hit rate when caching is enabled.

## Metrics (spec §19)

| Metric | Description |
|--------|-------------|
| Win rate | % of actionable signals with positive return at horizon |
| Mean return | Average directional return at 1d / 5d / 20d |
| Avg win / avg loss | Payoff ratio components |
| Max drawdown | On cumulative non-compounded return series |
| Alpha vs SPY/QQQ | Signal mean return minus benchmark buy-and-hold over same horizon |
| Watch-only rate | % of events blocked by risk agent |

**Actionable signals** exclude `high_risk_no_trade` and `watch_only` recommendations.

## How it works

```mermaid
flowchart LR
  prices[yfinance OHLCV] --> pine[Pine technical replay]
  pine --> pipeline[run_signal_pipeline]
  env[apps/api/.env] --> pipeline
  cache[.signal/backtests/cache] --> pipeline
  pipeline --> fusion[Fusion signal]
  fusion --> returns[Forward returns 1d/5d/20d]
  returns --> report[JSON + CSV report]
```

1. **Price data** — yfinance daily OHLCV (prototype; not production-grade). Fetches extra history before `--from` so ATR and relative volume are warmed up (same idea as TradingView chart history).
2. **Technical replay** — Python port of [`apps/pine/signalos_technical_layer.pine`](../apps/pine/signalos_technical_layer.pine)
3. **Pipeline** — [`run_signal_pipeline`](../apps/agents/agents/pipeline.py) with point-in-time news (`reference_time=bar_time`)
4. **Cache** — disk cache keyed by symbol, bar time, agent mode, model, and Finnhub presence
5. **Outcomes** — entry at bar close; exit at +N trading days using real closes
6. **Direction** — bearish fusion labels → short; otherwise long
7. **Validation split** — 80% in-sample / 20% out-of-sample by calendar days

Progress is logged to stderr:

```
Processing NVDA event 12/69 (2024-03-15)...
```

## Cost and performance

Each uncached live event runs **six Gemini calls** (technical, news, macro, fundamentals, risk, fusion). A 69-event split without cache is roughly 414 API calls.

| Strategy | When to use |
|----------|-------------|
| `--max-events 5` | Smoke test keys and pipeline before a full run |
| Disk cache (default) | Re-runs, tuning validation, report regeneration |
| `--no-cache` | Force fresh LLM output after prompt or model changes |
| `--llm-delay-ms 200` | Reduce rate-limit errors (increase if needed) |
| `--fallback` + `tune` | Fast parameter search; validate winner with live run |

## Limitations

- Daily bars only (no intraday)
- News history depends on Finnhub availability; empty key → neutral news agent
- Macro/fundamentals use seed JSON + Finnhub when available
- yfinance gaps and corporate actions may skew results
- Tuned weights are **not** auto-applied to production
- Live backtest results reflect historical LLM behavior, not guaranteed forward performance

## Related docs

- [paper-trade-pricing.md](agents/paper-trade-pricing.md) — live paper trades (GBM simulation, separate from backtest)
- [risk-rules.md](agents/risk-rules.md) — risk agent thresholds
- [spec.md](spec.md) §19 — testing plan
