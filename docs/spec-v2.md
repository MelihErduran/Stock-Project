# SignalOS v2 — Strategy Explainer

**Version:** 2.0
**Date:** 2026-07-13
**Owner:** Melih (founder + implementer)
**Supersedes:** the original v1 spec (paper-trading signal dashboard) as the product spec. v1 code is reused; v1 positioning is retired.
**Hackathon category (unchanged):** Money & Financial Access

---

## 1. One-sentence product

SignalOS lets a retail quant or finance student **describe a trading strategy in a simple DSL, backtest it against real historical prices with point-in-time news / macro / fundamentals context, and get a six-agent AI report that explains what environments the strategy worked in and what killed it.**

## 2. What changed and why

v1 chased trading edge — publishing an AI signal and hoping users trade it. The last live Grok backtest (in `.signal/backtests/backtest_out_sample_20260710_060507.json`) shows the honest answer:

| Metric        | In-sample | Out-of-sample |
| ------------- | --------- | ------------- |
| 5d win rate   | 52%       | 32%           |
| 5d mean       | +0.5%     | −1.5%         |
| 20d mean      | +0.06%    | −3.1%         |

That is a textbook overfit. Continuing on v1 means competing with hedge funds on their game. The asset that is *actually* differentiated is the **backtest harness plus six-agent point-in-time pipeline** — nobody in QuantConnect / TradingView Strategy Tester / backtrader ships an AI report that explains a strategy's PnL in terms of macro regime, news catalysts, earnings proximity, and fundamentals quality.

v2 turns that asset into the product.

## 3. What this is and is not

### This is

- A **research assistant** for people writing rule-based strategies.
- A **backtest engine** with real point-in-time news, macro calendar, and fundamentals.
- An **AI explainer** that reads the backtest and produces a plain-English report.
- A tool that teaches a student *why* a strategy broke in Q1 2024, not just *that* it did.

### This is not

- Not a live-trading platform.
- Not a broker.
- Not personalized investment advice.
- Not a signal-publishing service (v1's framing — retired).
- Not a Python code sandbox (out of scope: user-supplied code execution).

The MVP says **"your strategy," "backtest," "explanation," "regime analysis"** — never **"you should buy this."**

## 4. Target user and jobs-to-be-done

### Primary: Retail quant / algo hobbyist

- Reads r/algotrading, follows QuantConnect tutorials, has a "strategies.md" file of ideas.
- Job: "I have a rule I want to test. I want to know if it works, and if not, why."
- Willing to pay $20–50/mo for a real answer.

### Secondary: Finance student / investing club

- Coursework or club project on systematic strategies.
- Job: "Show me a strategy report I can present."
- Educational hook: the AI narrative teaches regime awareness.

### Tertiary: Finance educator / newsletter writer

- Publishes strategy write-ups to a Substack or Discord.
- Job: "Give me a backtest + narrative I can screenshot into my post."

Not targeted in MVP: prop firms, hedge funds, institutional. They have Bloomberg / QuantConnect Enterprise.

## 5. Product principles

1. **Explain, don't predict.** The report is retrospective. We describe what happened; we do not claim forward returns.
2. **Point-in-time or nothing.** No look-ahead. News, macro, and fundamentals are always sampled at bar time.
3. **DSL, not code.** Users cannot upload Python. They compose primitives we control.
4. **Every number links to evidence.** The report cites which news, which macro event, which earnings date.
5. **Overfitting is the enemy.** In-sample/out-of-sample split is mandatory and visible everywhere.
6. **Honest failure.** If a strategy loses, the report says so clearly. No spin.
7. **Fast iteration.** A user should be able to edit a strategy and re-run in under 30 seconds (with cache).

## 6. Keep / cut / add — inventory vs v1

### Keep (reuse as-is)

- `apps/agents/agents/` — all six agents (technical, news, macro, fundamentals, risk, fusion) and the pipeline in `pipeline.py`. Same LLM providers, same fallbacks.
- `apps/backtest/backtest/` — the entire harness (`runner.py`, `technical_replay.py`, `price_fetcher.py`, `metrics.py`, `forward_returns.py`, `cache.py`, `env.py`, `universe.py`).
- `apps/api/` — FastAPI + Alembic migrations + auth + user model.
- `apps/web/` — Next.js frame, auth pages, layout, Tailwind setup.
- Postgres tables: `users`, `alerts`, `feedback`, `evidence_settings`.

### Cut (remove or hide behind a flag)

- TradingView webhook receiver (`apps/api/app/routes/webhooks.py`, `technical_signals` table) — no longer the entry point.
- The `signal_runs` dashboard and per-user watchlist alerts (`apps/api/app/routes/signals.py`, `watchlist.py`, `services/email_alerts.py` for per-signal push). Watchlists become **strategy universes** instead of alert targets.
- Paper-trade GBM pricing (`services/price_model.py`, `paper_trades` table) — the backtest replaces this. Remove from primary nav; keep code for reference only.
- Pine Script webhook Pine file (`apps/pine/`) — retire; the Pine indicator vocabulary is now expressed in the DSL directly.
- Landing-page copy about "AI signals for your watchlist."

### Add (new)

- **Strategy DSL** — parser, validator, execution engine.
- **Strategy CRUD** — save, version, share strategies per user.
- **BacktestRun as a first-class object** — persisted, addressable, shareable.
- **Narrative Report Agent** — new agent that reads a completed backtest and writes the explanation.
- **Regime Analyzer** — slices trade outcomes by macro regime, news catalyst, earnings proximity, quality label.
- **Comparison view** — two strategies side-by-side, or one strategy across two date ranges.
- Landing page and pricing repositioned around "backtest + AI report."

## 7. Core user journey

```
Landing → Sign up → Onboarding (pick example strategy or blank)
  → Strategy editor (YAML DSL + live syntax check + inline docs)
  → Click "Run backtest" (universe + date range + horizon)
  → Progress screen (streams events processed / cached / total)
  → Report page:
      • Headline: PnL, Sharpe, alpha vs SPY/QQQ, IS vs OOS
      • Equity curve
      • Trade table with agent context per trade
      • Narrative sections: "What worked," "What broke," "Regime slices"
      • "Try these variants" (parameter suggestions)
  → Save, share via public URL, or fork
```

Second-run loop:

```
Edit DSL → Re-run (cache hit rate should be >80% if only a param changed)
  → Compare vs previous run in same tab
```

## 8. The Strategy DSL

**Format:** YAML. One document per strategy. Users edit it in a Monaco/CodeMirror text area with schema validation.

### 8.1 Grammar (informal)

```yaml
name: string                           # required
description: string                    # optional
version: int                           # bumped by editor on save

universe:
  symbols: [SYMBOL, ...]               # required, 1..25 tickers in MVP
  # or:
  preset: sp500_top100                 # one of: sp500_top100, nasdaq100, mag7

timeframe: 1D                          # MVP: 1D only

entry:
  side: long | short | both
  when: <BoolExpr>                     # required

exit:
  when: <BoolExpr>                     # optional; if omitted, defaults to time_in_trade >= 20
  stop_loss_pct: float                 # optional, e.g. 0.05 = 5% adverse
  take_profit_pct: float               # optional
  atr_stop_multiple: float             # optional, e.g. 2.0 -> stop at entry - 2*ATR
  time_stop_bars: int                  # optional, force-exit after N bars

filters:                               # block entry if any is true
  block_if: <BoolExpr>                 # e.g. fomc_within_hours < 24

sizing:
  method: fixed_dollar | atr_risk
  amount: 10000                        # fixed_dollar: dollars per trade
  risk_pct: 1.0                        # atr_risk: % of $100k account risked per trade

benchmarks: [SPY, QQQ]                 # default
horizons: [1, 5, 20]                   # forward return snapshots
```

### 8.2 Expression language `<BoolExpr>`

Boolean combinators:

```
all: [expr, expr, ...]     # AND
any: [expr, expr, ...]     # OR
not: expr
```

Atomic comparisons:

```
<indicator> <op> <value_or_indicator>
```

Where `<op>` is one of `>`, `>=`, `<`, `<=`, `==`, `crosses_above`, `crosses_below`.

### 8.3 Indicator vocabulary (MVP)

Reuses `apps/backtest/backtest/technical_replay.py` primitives. Add new ones only if strictly needed.

**Price/technical (already computed):**

| Name                     | Meaning                                        |
| ------------------------ | ---------------------------------------------- |
| `close`, `open`, `high`, `low` | Bar OHLC                                 |
| `ema(N)`                 | Exponential MA, length N                       |
| `sma(N)`                 | Simple MA, length N                            |
| `rsi(N)`                 | RSI length N                                   |
| `macd_line`, `macd_signal`, `macd_hist` | Fast=12/slow=26/signal=9 (fixed)|
| `atr(N)`                 | ATR length N                                   |
| `rel_vol(N)`             | volume / SMA(volume, N)                        |
| `bars_since_high(N)`     | Bars since N-bar high                          |

**Context (v2's differentiator — pulled from agent pipeline at bar_time):**

| Name                       | Source                                    | Range         |
| -------------------------- | ----------------------------------------- | ------------- |
| `news_score`               | News Agent `score` at bar_time            | -100..+100    |
| `news_confidence`          | News Agent `confidence`                   | 0..1          |
| `news_article_count`       | Number of relevant articles in lookback   | int           |
| `macro_regime`             | Macro Agent `regime_label`                | enum          |
| `fomc_within_hours`        | Hours to next FOMC (∞ if none in window)  | float         |
| `cpi_within_hours`         | Hours to next CPI release                 | float         |
| `earnings_within_hours`    | Hours to symbol's next earnings           | float         |
| `fundamentals_quality`     | Fundamentals Agent `quality_label`        | enum          |
| `fundamentals_score`       | Fundamentals Agent `score`                | 0..100        |
| `risk_penalty`             | Risk Agent `risk_penalty`                 | 0..1          |

**Trade state (available in `exit.when` only):**

| Name                | Meaning                                        |
| ------------------- | ---------------------------------------------- |
| `bars_in_trade`     | Bars since entry                               |
| `entry_price`       | Price at entry                                 |
| `mfe_pct`, `mae_pct`| Max favorable / adverse excursion              |
| `pnl_pct`           | Current unrealized %                           |

### 8.4 Full DSL example

```yaml
name: "EMA crossover with news + macro guard"
description: "Buy on 9/21 EMA cross-up, only in risk-on regime and non-negative news, block near FOMC/earnings."
version: 3

universe:
  symbols: [NVDA, AAPL, MSFT, GOOGL, AMZN, META, TSLA]
timeframe: 1D

entry:
  side: long
  when:
    all:
      - ema(9) crosses_above ema(21)
      - rsi(14) < 70
      - rel_vol(20) > 1.5
      - news_score >= 0
      - macro_regime == "risk_on"

exit:
  when:
    any:
      - ema(9) crosses_below ema(21)
      - bars_in_trade >= 20
  stop_loss_pct: 0.05
  atr_stop_multiple: 2.0

filters:
  block_if:
    any:
      - fomc_within_hours < 24
      - earnings_within_hours < 48
      - risk_penalty > 0.6

sizing:
  method: atr_risk
  risk_pct: 1.0

benchmarks: [SPY, QQQ]
horizons: [1, 5, 20]
```

### 8.5 Parsing & validation

- New module: `apps/backtest/backtest/dsl/` with:
  - `schema.py` — Pydantic model for the whole doc.
  - `parser.py` — YAML → AST.
  - `validator.py` — semantic checks (symbols exist, indicator lengths in range, referenced context vars are legal in the section).
  - `evaluator.py` — vectorized evaluation against a pandas frame.
- Reject on: unknown indicator, unknown symbol (case-insensitive resolve), invalid op for type (e.g. `macro_regime > 0`), context vars in `entry` that aren't available at bar-close, cyclic references.
- Cap complexity: max depth 5, max 25 atomic comparisons per section — prevents pathological configs.

### 8.6 Evaluation semantics

- All indicators are computed **once** per symbol over the full price frame (vectorized, pandas). Same code path as `technical_replay.py`.
- For each bar, `entry.when` is evaluated. If true and no position is open and `filters.block_if` is false → open trade at that bar's close.
- Exit is checked on every subsequent bar in order: `stop_loss_pct` → `atr_stop_multiple` → `take_profit_pct` → `time_stop_bars` → `exit.when`. First hit wins. Fill at that bar's close (MVP; no intrabar).
- No pyramiding. One position per symbol at a time.
- Sizing is bookkeeping only (position size is used for PnL scaling; there's no capital constraint check in MVP).

### 8.7 Point-in-time context lookups

For each **entry candidate bar** (before filter/gate evaluation), the engine calls `run_signal_pipeline(...)` with `reference_time = bar_time`. The result populates all `news_*` / `macro_*` / `fundamentals_*` / `earnings_*` / `risk_penalty` variables. Results are cached per `(symbol, bar_time, mode, provider_key_hash)` in `.signal/backtests/cache/` (same cache as v1 — reuse `apps/backtest/backtest/cache.py`).

**Critical:** context vars are only pulled on **candidate entry bars where the pure-technical `entry.when` is true**, not every bar. This keeps a 3-year run to hundreds of LLM calls, not tens of thousands.

## 9. Backtest engine (delta from v1)

Reuses `apps/backtest/backtest/runner.py` structure. Replaces the fixed technical-event replay with a DSL-driven event loop.

New module layout:

```
apps/backtest/backtest/
  runner.py           # entry point; rewritten to orchestrate DSL
  dsl/
    schema.py
    parser.py
    validator.py
    evaluator.py
    indicators.py     # pandas implementations for every DSL indicator
  engine/
    trade_loop.py     # entry/exit lifecycle, position bookkeeping
    fills.py          # bar-close fills + slippage model
  metrics.py          # extended: adds Sharpe, Sortino, exposure, turnover
  regime_slicer.py    # new: bucket trades by macro_regime, news_catalyst, earnings_flag
  report.py           # extended output schema
```

Key additions to `BacktestConfig`:

```python
strategy_yaml: str            # the DSL document
strategy_id: str | None       # links to a saved Strategy row
strategy_version: int
capital: float = 100_000      # notional account size for atr_risk sizing
slippage_bps: float = 5.0     # 5 bps each side (MVP; expose in advanced tab)
```

Output additions (per `BacktestResult`):

- `equity_curve` — daily notional PnL series
- `sharpe`, `sortino`, `max_drawdown_pct`, `exposure_pct`
- `alpha_vs_spy`, `alpha_vs_qqq` (already exist; extend to Sharpe alpha)
- `regime_slices` — dict of `{macro_regime: {trades, win_rate, mean_return, ...}}`
- `catalyst_slices` — same by dominant news catalyst
- `earnings_slices` — trades within N hours of earnings vs not
- `per_trade` — every trade with entry/exit price, PnL, plus the agent snapshot (`news.summary`, `macro.regime_label`, etc.) frozen at entry

## 10. AI narrative report — the moat

This is the differentiated piece. Everything above exists in some form in QuantConnect. This does not.

### 10.1 The Narrative Agent

New agent: `apps/agents/agents/narrative_agent.py`.

**Input:** the full `BacktestResult` (equity curve + metrics + per-trade + slices), plus the strategy DSL.

**Output (structured):**

```json
{
  "agent_name": "narrative_agent",
  "headline": "One-sentence honest summary of the strategy's behavior.",
  "verdict": "worked | mixed | broken",
  "confidence": 0.0,
  "sections": {
    "what_worked": {
      "summary": "Prose.",
      "evidence": [
        {"trade_id": "...", "reason": "...", "metric": "..."},
        ...
      ]
    },
    "what_broke": { "summary": "...", "evidence": [...] },
    "regime_behavior": {
      "risk_on":  {"trades": N, "win_rate": 0.xx, "note": "..."},
      "risk_off": {"trades": N, "win_rate": 0.xx, "note": "..."},
      ...
    },
    "catalyst_sensitivity": [
      {"catalyst": "earnings", "note": "..."},
      ...
    ],
    "overfitting_check": {
      "in_sample": {...},
      "out_of_sample": {...},
      "verdict": "clean | mild_overfit | severe_overfit",
      "reasoning": "..."
    },
    "variants_to_try": [
      {"change": "raise rel_vol threshold to 2.0", "hypothesis": "..."},
      {"change": "add exit on RSI > 80", "hypothesis": "..."},
      ...
    ]
  },
  "compliance_note": "This is historical analysis, not a forward return prediction."
}
```

### 10.2 Prompt structure

Prompt template at `apps/agents/prompts/narrative_agent.md`.

Sections in the prompt (in order):

1. **Role.** "You are a quantitative research analyst writing an honest post-mortem…"
2. **Anti-hallucination rules.**
   - Every claim must reference a metric or trade ID that appears in the JSON input.
   - No forward-looking statements. Past tense only.
   - If a slice has <5 trades, say "sample too small" instead of drawing a conclusion.
3. **Overfitting rules.**
   - If OOS win rate < IS − 10pp OR OOS mean_return sign flips → verdict must include "severe_overfit."
   - Never call a strategy "worked" if OOS alpha is negative.
4. **Structured input.** Compact JSON with the numbers, plus a top-K sample of best/worst trades with their agent snapshots.
5. **Output schema.** Enforced by response format / retry loop.

Run against Grok (already configured) with Gemini fallback. Cache narratives by `hash(BacktestResult + prompt version)` so a re-render is free.

### 10.3 Regime slicer

New module `regime_slicer.py`. Purely deterministic — the narrative agent reads its output rather than reasoning from raw trades. Slice types:

- `macro_regime` (risk_on / neutral / risk_off / event_risk_high)
- `news_polarity` (positive / neutral / negative buckets from `news_score`)
- `dominant_catalyst` (earnings, product, regulatory, none)
- `earnings_proximity` (< 48h, 48–168h, > 168h)
- `fundamentals_quality`

For each slice: trade count, win rate, mean return, mean holding period, top contributor and worst contributor by PnL.

This is what makes the narrative honest and specific ("your strategy is +18% mean return in risk_on and −7% in risk_off; the losses concentrate in earnings-adjacent trades") rather than mush.

## 11. Data model

Alembic migration `xxxx_v2_strategy_tables.py`.

### 11.1 New tables

```sql
strategies (
  id uuid pk,
  user_id uuid fk users,
  name text not null,
  description text,
  yaml text not null,           -- source of truth
  parsed_json jsonb not null,   -- cached AST for query
  version int not null default 1,
  is_public bool default false,
  forked_from_id uuid nullable fk strategies,
  created_at timestamptz,
  updated_at timestamptz
);
create index on strategies (user_id, updated_at desc);
create unique index on strategies (user_id, name);

backtest_runs (
  id uuid pk,
  user_id uuid fk users,
  strategy_id uuid fk strategies,
  strategy_version int not null,   -- snapshot; strategy YAML may change later
  strategy_yaml text not null,     -- snapshot for reproducibility
  config_json jsonb not null,      -- BacktestConfig snapshot
  status text not null,            -- queued | running | done | failed
  started_at timestamptz,
  finished_at timestamptz,
  error text,
  in_sample_metrics jsonb,
  out_sample_metrics jsonb,
  equity_curve jsonb,              -- [{date, equity}]
  per_trade_ref text,              -- object storage / disk path
  regime_slices jsonb,
  catalyst_slices jsonb,
  effective_agent_mode text,
  cache_hits int, cache_misses int,
  narrative_json jsonb,            -- Narrative Agent output; nullable until generated
  narrative_generated_at timestamptz,
  created_at timestamptz
);
create index on backtest_runs (user_id, created_at desc);
create index on backtest_runs (strategy_id, created_at desc);
```

### 11.2 Modified

- `users` — add `role` value `researcher` (default for new v2 signups). Existing v1 roles remain.
- Keep `alerts`, `feedback`, `evidence_settings` unchanged; wire them into v2 UI.

### 11.3 Deleted / deprecated

- Drop or leave orphaned (my preference: leave for one week, drop next migration): `technical_signals`, `signal_runs`, `agent_outputs`, `paper_trades`, `watchlist_items`. Their code paths get removed from routes.

## 12. API endpoints

FastAPI. All authenticated except health and public strategy view.

### 12.1 Strategies

```
POST   /strategies                    # {name, yaml, description?} → validate + save
GET    /strategies                    # list mine (paged)
GET    /strategies/{id}
PUT    /strategies/{id}               # replace yaml; bumps version
DELETE /strategies/{id}
POST   /strategies/{id}/fork          # copy to my account
GET    /strategies/{id}/public        # if is_public
POST   /strategies/validate           # dry-run parse+validate, no save; returns errors[]
```

### 12.2 Backtests

```
POST   /backtests                     # {strategy_id, config_overrides} → 202 with run_id
GET    /backtests                     # list mine
GET    /backtests/{id}                # full BacktestResult JSON
GET    /backtests/{id}/status         # poll: queued/running/done/failed + % complete
GET    /backtests/{id}/trades         # per-trade CSV/JSON
POST   /backtests/{id}/narrative      # (re)generate narrative; 202 with narrative_id
GET    /backtests/{id}/compare/{other_id}   # side-by-side diff of metrics + slices
DELETE /backtests/{id}
```

Backtest execution runs in-process background task in MVP (`asyncio.create_task` + a `Semaphore(1)` per user). Move to Cloud Tasks post-hackathon.

Progress endpoint returns:

```json
{
  "status": "running",
  "phase": "computing_context",  // parsing | fetching_prices | computing_indicators | scanning_entries | computing_context | applying_exits | scoring | narrative
  "events_total": 1284,
  "events_processed": 431,
  "cache_hits": 402,
  "cache_misses": 29
}
```

### 12.3 Universe / catalog

```
GET /universe/presets                 # sp500_top100 etc.
GET /universe/search?q=NV             # symbol autocomplete
GET /dsl/schema                       # returns JSON schema for the DSL — powers editor autocomplete
GET /dsl/examples                     # 5–10 starter strategies for onboarding
```

### 12.4 Admin / evidence (repurposed)

```
GET /admin/evidence
```

Returns v2 numbers: strategies created, backtests run, narratives generated, active users, revenue, testimonials.

## 13. UI pages

Next.js App Router. Reuse `apps/web/src/app/layout.tsx` shell.

### 13.1 Landing (`/`)

Rewrites v1 hero. Structure:

- Hero: "Test your trading strategy against 3 years of market history — and read the AI report that tells you why it worked or didn't."
- 30-second demo GIF: type a DSL, click Run, watch the report render.
- Three-tile "what makes this different": (1) point-in-time news+macro+fundamentals context, (2) six-agent AI report, (3) honest IS/OOS split.
- Pricing (see §15).
- Compliance line.
- CTA: "Try the demo strategy" (deep-links to `/strategies/demo` with a pre-loaded YAML).

### 13.2 Onboarding (`/onboarding`)

- Ask role (retail quant / student / educator / other).
- Ask experience (beginner / intermediate / advanced) — sets which example strategy is preloaded.
- Skip watchlist step from v1.

### 13.3 Strategy editor (`/strategies/{id}` or `/strategies/new`)

Layout: left column YAML editor (Monaco), right column preview panel.

- YAML editor with JSON-schema-driven autocomplete and inline errors from `POST /strategies/validate` (debounced 400ms).
- "Run backtest" button at top — opens a modal for date range, universe override, capital, and cache toggle.
- Right panel tabs: **Docs** (indicator reference), **Examples**, **History** (last 10 backtests of this strategy).

### 13.4 Backtest progress (`/backtests/{id}`)

- Streaming progress bar (poll or SSE `/backtests/{id}/status`).
- Cancels via DELETE.

### 13.5 Report page (`/backtests/{id}` when done)

Above the fold:

- Strategy name + version + date range + universe.
- Headline card: verdict badge (Worked / Mixed / Broken), one-sentence AI headline, IS vs OOS numbers side-by-side.
- Equity curve chart with strategy + SPY + QQQ overlay; toggle log/linear; shaded regions for IS/OOS.

Body:

- **Metrics grid.** Sharpe, Sortino, max DD, mean return per horizon, win rate per horizon, alpha vs SPY, alpha vs QQQ, exposure %, trade count. Every cell shows IS + OOS side-by-side.
- **Overfitting Check** — the AI's `overfitting_check` block prominently colored (green/yellow/red).
- **What Worked / What Broke** — two columns, each with the AI paragraph + a list of the 3–5 evidence trades. Each evidence trade expands to show entry/exit + the agent snapshot from that day (news headline, macro regime, earnings flag).
- **Regime slices** — bar chart of win rate by macro_regime and by news_polarity. Below: earnings-proximity histogram.
- **Trade table.** Paginated, sortable, filter by regime/catalyst. CSV download.
- **Variants to try.** AI's proposed edits with a "Fork with this change" button that opens the editor pre-filled.
- Sticky footer: **Share** (toggles `is_public`, produces a share URL) + **Fork strategy** + **Re-run**.

### 13.6 Compare (`/backtests/{id}/vs/{other_id}`)

- Side-by-side metric grid.
- Delta column highlighting biggest differences.
- AI diff paragraph — Narrative Agent invoked with both runs.

### 13.7 Admin (`/admin`)

- Evidence metrics.
- Recent backtests (all users).
- Testimonials/feedback CRUD (from v1).
- Alert log (from v1) — repurpose to log run failures and quota events.

### 13.8 Public strategy view (`/s/{public_id}`)

- Read-only view of the YAML + latest public backtest report.
- "Fork" CTA behind auth.
- SEO metadata for share cards. Good acquisition surface.

## 14. Compliance

Simpler than v1 because we do not publish forward signals. Required lines:

- On every report: "This is historical backtest analysis with known limitations (daily bars, look-ahead-free news to Finnhub availability, no execution costs beyond a fixed slippage assumption). Past performance does not predict future returns. Not investment advice."
- On landing and pricing: "SignalOS is a research tool. It does not execute trades, provide personalized advice, or guarantee results."
- The DSL cannot output "buy" or "sell" language in reports — only "the strategy entered a long / exited."
- No user PII collected beyond email.

Regulatory posture note: **backtesting research tools with no personalized recommendations and no signal publishing sit well outside investment adviser territory.** This is a materially safer product than v1.

## 15. Pricing / GTM

### 15.1 Pricing (test)

- **Free:** 3 backtest runs/day, single-symbol universes only, fallback agents only (no live LLM narrative), 90 days of history.
- **Researcher ($19/mo):** 50 runs/day, universes up to 25 symbols, live agents, 3 years of history, share links, comparison view.
- **Educator ($79/mo):** 500 runs/day, universe presets, PDF export of report, embed in Substack, up to 5 seats.

Payment: Stripe Payment Link (already wired from v1 — `NEXT_PUBLIC_PAYMENT_LINK`).

### 15.2 GTM channels

- **r/algotrading** — post a "here's my strategy's real backtest with AI post-mortem" write-up using the public share URL. Do this weekly.
- **Discord servers** for algo trading (SMB Capital, TradingView public rooms, QuantConnect Discord).
- **HackerNews Show HN.** The "AI reads your backtest and tells you it's overfit" angle is discussion-friendly.
- **Twitter finance:** post a screenshot of a famously bad strategy (e.g. buy-the-dip TSLA) with the AI report calling it out.
- **Finance-club outreach** to 10 target universities.

### 15.3 Public strategies as growth loop

Every public backtest is a landing page. If someone shares one, that URL becomes SEO + social proof. Aim: 50 public strategies in the first month.

## 16. Success metrics (14-day submission target)

- **Product working:** demo strategy loads, runs, and produces a real AI report in <60s (cached) or <5min (uncached).
- **Users:** 100+ signups, 30+ ran a backtest, 15+ ran ≥3 backtests.
- **Revenue:** 5+ paid subscribers or committed pilots.
- **Evidence:** 200+ backtests logged, 50+ narratives generated, 10+ public shared strategies, 5+ testimonials.

## 17. 14-day build sequence

Each day ends with a demo-able artifact. Work top-to-bottom; don't parallelize.

### Day 1 — DSL v0 + evaluator

- Add `apps/backtest/backtest/dsl/{schema,parser,validator,evaluator}.py`.
- Support technical indicators only (defer context vars). Support `all`/`any`/`not`, all comparators.
- Unit tests: 30+ cases covering happy path, unknown indicator, cyclic ref, type mismatch.
- CLI: `./signal backtest run --strategy path/to/strategy.yaml` should run a technical-only backtest end-to-end using the new DSL.

**Ship criterion:** DSL replaces the fixed technical rules from `technical_replay.py` for at least the EMA-crossover example. Metrics match the old harness within noise.

### Day 2 — Context vars + point-in-time gating

- Extend evaluator with all `news_*`, `macro_*`, `fomc_within_hours`, `earnings_within_hours`, `fundamentals_*`, `risk_penalty`.
- Route through existing `run_signal_pipeline` at candidate entry bars only; cache aggressively.
- Add `filters.block_if` semantics.

**Ship criterion:** the `docs/spec-v2.md` §8.4 example strategy runs end-to-end and its trade table shows different trades from a technical-only variant of the same rules.

### Day 3 — Trade lifecycle + fills

- New `engine/trade_loop.py`. Position bookkeeping, stops, take-profits, ATR stops, time stops.
- Slippage model (`slippage_bps`, applied both sides).
- Sizing (fixed_dollar, atr_risk).
- Compute equity curve.

**Ship criterion:** equity curve renders in a script; trades reconcile with hand-verified spreadsheet on a 5-trade example.

### Day 4 — Extended metrics + regime slicer

- Extend `metrics.py` with Sharpe, Sortino, exposure, turnover.
- Add `regime_slicer.py`.
- Extend report writer to emit `regime_slices`, `catalyst_slices`, `earnings_slices`, `equity_curve`.

**Ship criterion:** JSON report includes all slice tables and matches a hand check on one small run.

### Day 5 — Alembic migration + strategies API

- Migration for `strategies` + `backtest_runs` tables. Drop v1 tables in a *separate* migration (do not lose test data yet).
- Implement `/strategies`, `/strategies/validate` endpoints in `apps/api/app/routes/strategies.py`.
- Implement `/dsl/schema` and `/dsl/examples`.

**Ship criterion:** curl can CRUD strategies; validate returns useful errors.

### Day 6 — Backtest API + background execution

- Implement `/backtests` POST/GET/status/DELETE.
- Background execution with in-memory task registry (`asyncio.Task`s keyed by run_id). Persist status to DB every phase.
- Object storage / disk for `per_trade_ref` (MVP: dump JSON to `.signal/backtests/runs/{id}.json`).

**Ship criterion:** curl kicks off a run, polls status, gets a full report JSON.

### Day 7 — Narrative Agent v0

- New agent + prompt at `apps/agents/agents/narrative_agent.py`, `apps/agents/prompts/narrative_agent.md`.
- Runs against Grok (existing config); Gemini fallback.
- Output validated against JSON schema; one retry on schema violation.
- Persist to `backtest_runs.narrative_json`. Cache by `hash(metrics + slices + prompt_version)`.
- Anti-hallucination test: run against a known dataset, assert every evidence trade_id exists.

**Ship criterion:** for the §8.4 example strategy, the narrative correctly identifies the OOS underperformance and cites specific losing trades.

### Day 8 — Web: strategy editor

- Next.js Monaco editor at `/strategies/new` and `/strategies/{id}`.
- JSON-schema autocomplete fed by `/dsl/schema`.
- Debounced validate.
- Docs panel from `/dsl/schema`.

**Ship criterion:** a user can type a valid strategy, save, edit.

### Day 9 — Web: run modal + progress screen

- Modal on the editor: date range, universe (multi-select), capital, cache toggle.
- Progress screen at `/backtests/{id}` polling `/status`.
- Cancel button.

**Ship criterion:** click run → progress → landing on report page when done.

### Day 10 — Web: report page (metrics + equity curve + trade table)

- Report page skeleton with metrics grid, equity curve (Recharts or lightweight-charts), trade table.
- IS/OOS toggle everywhere.
- Trade row expansion showing agent snapshot.

**Ship criterion:** a saved backtest renders fully; CSV export works.

### Day 11 — Web: narrative + slices

- Narrative sections rendered (headline, verdict, what worked, what broke, overfitting check, variants).
- Regime slice charts.
- "Fork with this change" button (variants panel) round-trips to a pre-filled editor.

**Ship criterion:** the report tells a complete story a non-quant can read in 3 minutes.

### Day 12 — Landing + onboarding + share links

- Rewrite `/` per §13.1.
- Rewrite onboarding per §13.2.
- Public share URL `/s/{public_id}` with SEO tags.
- Demo strategy live at `/s/demo`.

**Ship criterion:** an unauthenticated user can view a public backtest.

### Day 13 — Compare view + evidence dashboard + polish

- `/backtests/{id}/vs/{other_id}` diff view.
- `/admin` and `/evidence` repurposed for v2 metrics.
- Empty states, errors, keyboard shortcuts (Cmd-Enter to run), rate-limit messaging on free tier.

**Ship criterion:** two backtests can be compared; hackathon evidence page screenshots cleanly.

### Day 14 — GTM prep

- Payment link tested; Free / Researcher / Educator tiers gated.
- 5 seed public strategies published (EMA crossover, RSI mean-reversion, breakout, "buy the dip TSLA," momentum with earnings block).
- Post one public writeup on r/algotrading using a real backtest.
- Demo video shot, submission form filled.

**Ship criterion:** a first external user can sign up, load a demo, run their own strategy, and see a report.

## 18. Risks and mitigations

### Risk: DSL is too limited to be interesting

Mitigation: seed the vocabulary with everything already in `technical_replay.py` plus every agent context variable. If a target user hits a wall in the first week, add exactly the missing primitive — not a category of primitives.

### Risk: DSL is too flexible → users overfit like crazy

Mitigation: IS/OOS split is mandatory and displayed in the headline. Narrative Agent explicitly calls out overfitting per §10.2 rules. `variants_to_try` never suggests parameter sweeps; only structural changes.

### Risk: Live LLM narratives are expensive

Mitigation: narratives are cached per `(metrics + slices + prompt_version)` hash. Free tier uses fallback narrative (deterministic template that reads slices). Grok is cheap.

### Risk: yfinance data quality (dividends, splits, delisted)

Mitigation: document as a limitation in every report footer. Ship with SPY/QQQ benchmarks that are stable. Post-hackathon: swap to Polygon or Twelve Data.

### Risk: users want Python, not YAML

Mitigation: v2 launches YAML-only. Track how often users hit the "I want Python" wall. If it dominates in first 30 days, add a Python-via-sandbox tier for Educator plan post-hackathon (Docker + no network + timeout).

### Risk: nobody cares

Mitigation: validation gate at Day 11. Ship a public backtest to r/algotrading with the DSL and narrative. If < 20 real reactions and 0 signups, pivot to Option 2 (daily brief) with the same backend.

## 19. Migration plan from v1 in the repo

Order of operations to preserve a working `main`:

1. Land Days 1–4 on a branch `v2/backtest-dsl` without touching v1 routes. Backtest CLI works with `--strategy` alongside the old flags.
2. Land Days 5–7 (API + narrative) on `v2/api`. New endpoints only; nothing removed.
3. Feature-flag the v2 web at `/v2/*` while v1 UI still runs at `/`.
4. Once Day 11 ships and demo strategy runs, swap `/` to v2 in one PR that also deletes v1 routes and pages. Keep Alembic migrations reversible for 7 days.
5. Two migrations later, drop `technical_signals`, `signal_runs`, `agent_outputs`, `paper_trades`, `watchlist_items`.

## 20. Definition of done

- A signed-in user can:
  1. Load an example DSL strategy in the editor.
  2. Edit it and get inline syntax errors.
  3. Run a backtest across 7 symbols × 3 years.
  4. See progress stream through phases.
  5. Land on a report with metrics, equity curve, trade table, regime slices, and an AI narrative.
  6. Share it publicly.
  7. Fork a variant.
- The narrative is grounded (every cited trade exists) and honest (overfit reports say "severe_overfit" when they should).
- Free / Researcher / Educator tiers gate correctly.
- Compliance footer visible on every report and landing page.
- Deployed to Cloud Run or Vercel + Cloud Run and accessible via a public URL with a demo account.
