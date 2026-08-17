# SignalOS v3 — Daily Portfolio Evaluator

**Version:** 3.0
**Date:** 2026-07-16
**Owner:** Melih (founder + implementer)
**Relationship to other specs:** This is an **alternative** direction to [`spec-v2.md`](spec-v2.md), not a successor. It reuses the same v1 codebase but for a different product. Only one of v2 / v3 should ship. Compare and pick.
**Hackathon category (unchanged):** Money & Financial Access

---

## 1. One-sentence product

SignalOS is a **daily portfolio evaluator**: the user uploads their real positions (ticker, shares, cost basis), and every morning our six-agent pipeline produces a per-position card with a multi-horizon directional read (1-day / 5-day / 20-day) plus a portfolio-wide summary that flags concentration, sector, macro, and earnings risks — all framed as research, not recommendations.

## 2. Why this shape

The honest read on v1 (from `.signal/backtests/backtest_out_sample_20260710_060507.json`) is that we can't reliably predict returns better than a coin flip. That kills v1's "here's a signal, act on it" framing.

But most retail investors don't want *predictions* — they want **context on the stocks they already own.** They opened a brokerage app this morning, saw NVDA down 3%, and want to know: *is anything actually wrong, or is this noise?* The six-agent pipeline (news + macro + fundamentals + technicals + risk + fusion) with point-in-time data is genuinely good at answering that question, because "explain what's going on" is a much easier LLM task than "predict tomorrow's return."

v3 turns the pipeline from a *signal generator* into a *daily explainer* attached to positions the user already holds. The user does not act on our output; they use it to know **what to pay attention to** across the ~15 tickers they own.

## 3. What this is and is not

### This is

- A **daily brief** anchored to your actual portfolio.
- A **per-position evaluator** with multi-horizon directional bias + honest explanation.
- A **portfolio-level risk mirror** (concentration, sector, macro, earnings cluster).
- A tool that says *"here's what changed since yesterday on your positions."*

### This is not

- Not a broker, not a trade executor, not a robo-advisor.
- Not a stock picker, screener, or "buy this next" service.
- Not personalized financial advice. We never say buy / sell / trim / hold.
- Not a real-time (intraday) tool in MVP.
- Not connected to your brokerage by default (manual/CSV upload always works). Optional read-only Robinhood linking via SnapTrade is supported — no order routing.

The MVP says **"your positions," "directional bias," "what to watch," "risk flags,"** never **"you should sell this."**

## 4. Target user and jobs-to-be-done

### Primary: Self-directed retail investor with a real portfolio

- Owns 5–30 stocks/ETFs. Checks their brokerage 1–3× a day.
- Reads financial Twitter, subscribes to a newsletter or two.
- Job: *"Tell me if I need to pay attention to anything in my portfolio today, and why."*
- Willing to pay $10–30/mo to reduce brokerage-scrolling anxiety.

### Secondary: Long-term holder who "forgets" their positions

- Buy-and-hold investor who wants monthly-ish check-ins without staring at prices.
- Job: *"Once a week, tell me if my thesis is still intact."*
- Uses 20-day horizon and portfolio summary heavily.

### Tertiary: Investment club / family office lite

- A small group manages a shared portfolio.
- Job: *"Give me a defensible weekly writeup we can discuss."*
- Educator-plan target.

Not targeted in MVP: day traders (wrong horizon), options traders (out of scope), institutional (Bloomberg exists).

## 5. Product principles

1. **The user's actual positions are the unit of value.** No generic ticker lists. Everything the app renders references *their* holdings.
2. **Multi-horizon by default.** 1d / 5d / 20d are shown side-by-side so short-term noise doesn't dominate the story.
3. **Explain the read, don't prescribe an action.** Directional bias + factors + risk flags. No buy/sell verbs.
4. **Day-over-day change is a first-class signal.** If yesterday's 5d bias was bullish and today it's bearish, that's the headline.
5. **Portfolio > sum of positions.** Concentration, correlation, macro exposure are things individual position cards cannot show. The portfolio agent must surface them.
6. **Cost basis is the user's context, not a tax opinion.** We show unrealized PnL. We do not offer tax-loss harvesting advice.
7. **Honest missing data.** If we can't find news for a small-cap or fundamentals for an ETF, we say so instead of hallucinating.

## 6. Keep / cut / add — inventory vs the current codebase

### Keep (reuse as-is)

- `apps/agents/agents/` — all six agents. `pipeline.py` is the workhorse; we call it once per position per day.
- Postgres tables: `users`, `alerts`, `feedback`, `evidence_settings`.
- `apps/api/app/services/email_alerts.py` — repurpose for the morning digest email.
- Onboarding + auth + Stripe payment link (`apps/web/src/app/onboarding`, `login`, `signup`).
- `apps/api/app/routes/admin.py` — admin evidence panel.

### Cut (remove or hide)

- TradingView webhook receiver (`apps/api/app/routes/webhooks.py`, `technical_signals` table). The trigger is now a daily cron, not a webhook.
- `signal_runs` / `watchlist_items` in their current shape. Replaced by `position_evaluations` and `portfolios`/`positions`.
- Paper-trade GBM pricing (`services/price_model.py`, `paper_trades`). Retire.
- Pine Script (`apps/pine/`). Retire.
- v1 dashboard cards and landing copy.
- Backtest harness (`apps/backtest/`) — keep the code around for internal calibration, but it is **not** exposed to users in v3. If v2 is dropped this can stay dormant.

### Add (new)

- **Portfolio + Position CRUD** with CSV upload and manual entry.
- **Nightly evaluation job** — runs the six-agent pipeline per position, produces multi-horizon fusion.
- **Portfolio Agent** — new agent that reads all positions together and writes cross-cutting notes.
- **Portfolio Snapshot** — daily materialized view of the portfolio + per-position evaluations.
- **Position card** UI: multi-horizon bias, day-over-day delta, factors, risk flags, sources.
- **Portfolio summary** UI: total value, day P/L, sector exposure, concentration, earnings cluster, portfolio-wide risk flags.
- **Morning email digest** — top movers, top signals-changed, portfolio flags.
- **Sector metadata provider** — Finnhub company profile + seeded fallback for top-500 tickers.

## 7. Core user journey

```
Landing → Sign up → Onboarding
  → Create portfolio (name) → Upload CSV or paste rows → Preview + fix errors → Save
  → First evaluation runs on-demand (30–90s) → land on Dashboard

Dashboard (daily loop):
  → Portfolio summary card at top (total value, day P/L, risk flags, "what changed since yesterday")
  → Position cards below, sorted by "attention score" (biggest bias change first)
  → Click a card → position detail page with full agent breakdown

Ongoing:
  → Nightly job re-evaluates at 6am ET
  → Morning email at 7am user's local time
  → On-demand refresh button (rate-limited)
  → Edit portfolio: add/remove/update positions any time
```

## 8. Portfolio upload

### 8.1 CSV format (canonical)

```csv
symbol,shares,cost_basis_per_share,acquired_date
NVDA,100,450.20,2024-03-15
AAPL,50,180.50,
SPY,25,510.00,2023-11-02
```

- `symbol` — required. Uppercased. Validated against `/universe/symbols` on submit.
- `shares` — required. Positive number. Fractional shares OK (Robinhood/Fidelity partial-shares).
- `cost_basis_per_share` — required (see §8.4 for lots).
- `acquired_date` — optional, ISO date. Used only for "held for <1yr / >1yr" display; **not** for tax advice.

Extra columns are ignored with a warning. A template CSV is offered as a download.

### 8.2 Manual entry

Same four fields in a table UI. Add / remove rows. Same validation. Bulk paste from spreadsheet works via clipboard.

### 8.3 Broker linking (Robinhood via SnapTrade)

Optional read-only Robinhood linking through SnapTrade. Creates a dedicated synced portfolio, stores per-buy lots in `broker_lots`, and rolls holdings into `positions` in replace mode. Crypto and options are excluded. Screenshot OCR remains future work.

### 8.4 Multiple lots

MVP manual entry: **one average cost basis per symbol.** Broker-synced portfolios store full per-buy history in `broker_lots` and surface it on the position detail page. Post-MVP for manual portfolios: allow one row per lot.

### 8.5 Portfolio size limits

Free: 10 positions per portfolio, 1 portfolio.
Personal: 50 positions per portfolio, 3 portfolios.
Investor: 200 positions per portfolio, 10 portfolios.

Hard caps are enforced server-side on save.

## 9. Daily evaluation pipeline

### 9.1 Trigger

- **Nightly cron** at 05:30 America/New_York for every active portfolio. Configurable per-user timezone for the "morning" email delivery, but the *evaluation itself* runs on ET because that's when market data settles.
- **On-demand refresh** from the UI. Rate-limited per tier (Free: 1/day extra, Personal: 3/day, Investor: 10/day). Uses the same code path.
- **Portfolio change trigger** — when a user adds a position, evaluate just that one position immediately (single-position pipeline call).

### 9.2 Per-position pipeline call

For each `(portfolio, position)` on evaluation day:

1. Build a `TechnicalSignalInput` from the last daily bar (close/volume/ATR/etc.) using the same math as `apps/backtest/backtest/technical_replay.py`. **Note:** the daily bar comes from yfinance in MVP; document this as a prototype-grade source.
2. Call `run_signal_pipeline(technical_input, reference_time=today_close_et, ...)`. This returns technical + news + macro + fundamentals + risk + fusion outputs — same code as today.
3. Run **three fusion variants** with three different weight vectors to produce a bias per horizon (see §9.3).
4. Compute day-over-day delta by comparing to yesterday's evaluation (see §9.4).
5. Persist to `position_evaluations` linked to a `portfolio_snapshot`.

Cache: same disk cache used by the backtest harness (`.signal/portfolio_cache/` in MVP). Cache key: `(symbol, evaluation_date, mode, provider, prompt_version)`. A single position re-evaluated within a day is a cache hit.

### 9.3 Multi-horizon fusion

The current fusion agent produces one `final_score`. For v3 we run three fusions with three weight vectors:

| Horizon | Technical | News | Macro | Fundamentals | Risk penalty | Rationale |
|---------|-----------|------|-------|--------------|--------------|-----------|
| 1d      | 0.45      | 0.25 | 0.15  | 0.05         | 0.20         | Price action + fresh news dominate. |
| 5d      | 0.30      | 0.20 | 0.15  | 0.15         | 0.20         | Current baseline (matches v1). |
| 20d    | 0.15      | 0.10 | 0.20  | 0.35         | 0.20         | Fundamentals + regime dominate. |

Each fusion output maps to a `bias` from `final_score` (not the LLM signal label):

- `strong_bullish` (≥ 70), `bullish` (35–69), `lean_bullish` (15–34), `neutral` (−14..14), `lean_bearish` (−34..−15), `bearish` (−69..−35), `strong_bearish` (≤ −70).
- Lean bands exist so typical weight-driven score spreads across 1d/5d/20d are visible instead of collapsing into one coarse label.
- Additional label `high_risk_watch` when the risk agent trips the no-trade rule (still shown, but with a warning banner).

Confidence per horizon is the fusion agent's own confidence, capped by the risk agent per v1's rules.

Weights are configurable per user in Personal+ tiers ("aggressive" / "balanced" / "conservative" presets that only shift the weight vector).

### 9.4 Day-over-day delta

For each position, compare today's evaluation to yesterday's:

- `bias_change_1d`: did today's 1d bias label move? (`bullish → neutral`, etc.)
- `bias_change_5d`, `bias_change_20d`: same at longer horizons.
- `driver_change`: did the top positive or negative factor change? (E.g. "news" was the top positive yesterday, now it's "technical.")
- `new_risk_flags`: list of risk flags present today but not yesterday.

**Attention score** — an integer that sorts the dashboard. Weighted sum of:
- +3 per horizon whose bias moved.
- +2 for each new risk flag.
- +1 for large price move (|day return| > 1.5 × 30-day realized vol).
- +5 if any horizon flipped bullish↔bearish (not to neutral).
- +5 if `high_risk_watch` is newly active.

Positions with attention score ≥ 5 are the "top movers" for the morning email.

## 10. Portfolio-level analysis

Runs after all position evaluations are done for a snapshot.

### 10.1 Deterministic metrics (in `services/portfolio_metrics.py`)

- **Total value** — Σ `shares × current_price`.
- **Day P/L $ and %** — vs previous close.
- **Total unrealized P/L $ and %** — vs weighted cost basis.
- **Position weights** — % of portfolio value per position.
- **Concentration** — top-1, top-3, top-5 weight; Herfindahl index. Flag if top-1 > 25% or top-3 > 60%.
- **Sector exposure** — sum weights by sector. Flag if any sector > 40% (using sector map from §10.3).
- **Macro exposure** — categorize positions as Fed-sensitive (long-duration tech, REITs), commodity-linked, defensive, cyclical, based on a static tag table. Flag if `event_risk_high` from macro agent and Fed-sensitive weight > 50%.
- **Earnings cluster** — count positions with earnings within the next 7 days. Flag if ≥ 3 positions or if positions summing to > 30% of portfolio.
- **Correlation risk (MVP-lite)** — count "all mega-cap tech" or "all energy" concentrations via sector map. Actual correlation matrix is post-MVP.

### 10.2 Portfolio Agent (new)

A new agent at `apps/agents/agents/portfolio_agent.py` that reads:

- The deterministic metrics from §10.1.
- The bias labels and top factors of each `position_evaluation`.
- The list of active risk flags across positions.

Produces:

```json
{
  "agent_name": "portfolio_agent",
  "headline": "One-sentence read on the portfolio's current state.",
  "verdict": "steady | mixed | attention_needed",
  "confidence": 0.0,
  "sections": {
    "concentration_note": "...",
    "sector_note": "...",
    "macro_note": "...",
    "earnings_cluster_note": "...",
    "cross_position_themes": ["...", "..."]   // e.g. "3 of your positions are China-exposed and China policy risk was flagged today"
  },
  "risk_flags": ["...", "..."],
  "sources": [ {...} ],
  "compliance_note": "..."
}
```

Anti-hallucination rules in the prompt (`apps/agents/prompts/portfolio_agent.md`):

- Every claim must reference either a position ticker + a metric from §10.1, or a factor from a specific position's agent output.
- If a metric is not flagged, do not manufacture a concern.
- No action verbs.
- If concentration / sector / macro / earnings metrics are all inside normal ranges, `verdict` must be `steady` and the sections must say so plainly.

Run against the configured LLM provider (Grok or Gemini). Cache by `hash(snapshot metrics + position bias summary + prompt version)`.

### 10.3 Sector metadata

Source: Finnhub `/stock/profile2?symbol=X` → `finnhubIndustry` and `gicsSector`. Fetched once per symbol, cached forever until manual refresh.

Fallback: seed JSON at `apps/api/app/data/sectors_seed.json` covering S&P 500 top-500 + top 30 ETFs. If neither source has it, sector displays as "Unknown" and the position is excluded from sector exposure calc with a footnote.

## 11. Position evaluation card — visual and content spec

### 11.1 Compact card (dashboard grid)

Fields visible without expanding:

- Ticker + logo + company name (fetched from Finnhub profile).
- Current price + day change % (colored).
- Position: shares × price = $ value + weight % of portfolio.
- Unrealized P/L: $ and %, colored, with cost basis shown small.
- **Bias row:** three pill badges labeled `1D`, `5D`, `20D`. Each shows the bias label with color. Below each: confidence bar (0–100%).
- **Δ from yesterday** — small badge if any bias changed (e.g. `5D: bullish → neutral`).
- Risk flag chips (up to 3).
- "Attention" indicator on the top-right if attention score ≥ 5.

Sort options for the grid: Attention (default), $ Value, Weight, Day %, Unrealized %.

### 11.2 Expanded / detail page (`/positions/{id}`)

Full agent breakdown:

- Top: same summary as compact card.
- **What changed since yesterday** section — always first, prominent. Empty state: "No significant change since yesterday."
- **Directional bias** section — three horizons. For each: the label, the confidence, and the AI-written explanation (3–4 sentences), plus the top 3 positive factors and top 3 negative factors.
- **News** — news agent's summary + source list with dates and URLs.
- **Macro / Fed** — regime label + upcoming events + macro agent's note. Red banner if `event_risk_high`.
- **Fundamentals** — quality label + score + earnings date + earnings risk banner if within 48h.
- **Risk** — active flags with plain-English descriptions.
- **What to watch** — 2–4 bullet points auto-generated by the fusion prompt: e.g. "watch for earnings call Aug 27," "watch for close below 200-day EMA," "watch if CPI print exceeds 3.2%."
- **History** — small chart of the last 30 days' 5d bias trajectory.

Compliance footer on every card and page.

## 12. Portfolio summary card — visual and content spec

Top of the dashboard, above the position grid.

- **Portfolio name** + last evaluated timestamp + Refresh button.
- **Total value** + day P/L $ / % + total unrealized P/L $ / %.
- **Portfolio Agent headline** — the AI's one-sentence read + verdict badge (`steady` / `mixed` / `attention_needed`).
- **Risk flag row** — chips for each active portfolio-wide flag: concentration, sector overweight, macro exposure, earnings cluster. Click for the Portfolio Agent's specific note.
- **What changed since yesterday** — one-line summary of the biggest bias movement, biggest price mover, and any new portfolio flags.
- **Charts strip** — three small charts:
  1. Value over last 30 days.
  2. Sector exposure pie.
  3. Bias distribution across positions (stacked bar: N bullish / N neutral / N bearish at 5d).

Below the summary: the position card grid.

## 13. Data model

Alembic migration `xxxx_v3_portfolio_tables.py`.

### 13.1 New tables

```sql
portfolios (
  id uuid pk,
  user_id uuid fk users,
  name text not null,
  timezone text not null default 'America/New_York',
  weight_preset text not null default 'balanced',   -- balanced|aggressive|conservative
  email_digest_enabled bool not null default true,
  email_digest_hour int not null default 7,          -- local hour
  created_at timestamptz,
  updated_at timestamptz
);
create unique index on portfolios (user_id, name);

positions (
  id uuid pk,
  portfolio_id uuid fk portfolios,
  symbol text not null,
  shares numeric(18,6) not null check (shares > 0),
  cost_basis_per_share numeric(18,4) not null check (cost_basis_per_share >= 0),
  acquired_date date,
  created_at timestamptz,
  updated_at timestamptz
);
create index on positions (portfolio_id);
create unique index on positions (portfolio_id, symbol);

portfolio_snapshots (
  id uuid pk,
  portfolio_id uuid fk portfolios,
  snapshot_date date not null,        -- ET calendar date
  evaluated_at timestamptz not null,
  status text not null,               -- running|done|failed|partial
  total_value numeric(18,2),
  day_pnl numeric(18,2),
  day_pnl_pct numeric(9,4),
  total_unrealized_pnl numeric(18,2),
  total_unrealized_pct numeric(9,4),
  metrics_json jsonb,                 -- concentration, sector exposure, etc.
  portfolio_agent_json jsonb,         -- portfolio agent output
  effective_agent_mode text,
  cache_hits int, cache_misses int,
  error text
);
create unique index on portfolio_snapshots (portfolio_id, snapshot_date);
create index on portfolio_snapshots (portfolio_id, evaluated_at desc);

position_evaluations (
  id uuid pk,
  portfolio_snapshot_id uuid fk portfolio_snapshots,
  position_id uuid fk positions,
  symbol text not null,
  evaluated_at timestamptz not null,
  current_price numeric(18,4),
  day_change_pct numeric(9,4),
  unrealized_pnl_pct numeric(9,4),
  bias_1d text, confidence_1d numeric(4,3),
  bias_5d text, confidence_5d numeric(4,3),
  bias_20d text, confidence_20d numeric(4,3),
  attention_score int,
  bias_change_1d text, bias_change_5d text, bias_change_20d text,
  new_risk_flags jsonb,
  technical_json jsonb, news_json jsonb, macro_json jsonb,
  fundamentals_json jsonb, risk_json jsonb,
  fusion_1d_json jsonb, fusion_5d_json jsonb, fusion_20d_json jsonb,
  card_summary text,
  what_to_watch jsonb
);
create index on position_evaluations (portfolio_snapshot_id);
create index on position_evaluations (position_id, evaluated_at desc);

sector_metadata (
  symbol text pk,
  company_name text,
  sector text,
  industry text,
  macro_tag text,        -- fed_sensitive|defensive|cyclical|commodity|other
  source text,           -- finnhub|seed
  updated_at timestamptz
);
```

### 13.2 Modified

- `users` — no schema change; default plan for new v3 signups is `personal_beta`.
- `alerts` — reused. `type` values: `morning_digest`, `manual_refresh_receipt`.

### 13.3 Deleted / deprecated

- `technical_signals`, `signal_runs`, `agent_outputs`, `paper_trades`, `watchlist_items` — drop in a second migration after v3 has been in prod for 7 days.

## 14. API endpoints

All authenticated except `/health`.

### 14.1 Portfolios

```
POST   /portfolios                       # {name, timezone?}
GET    /portfolios                       # list mine
GET    /portfolios/{id}
PUT    /portfolios/{id}                  # rename, timezone, weight_preset, email settings
DELETE /portfolios/{id}
```

### 14.2 Positions

```
POST   /portfolios/{id}/positions            # {symbol, shares, cost_basis_per_share, acquired_date?}
POST   /portfolios/{id}/positions/bulk       # CSV upload or JSON array; returns validation report
GET    /portfolios/{id}/positions
PUT    /portfolios/{id}/positions/{pid}
DELETE /portfolios/{id}/positions/{pid}
```

Bulk endpoint response:

```json
{
  "accepted": [{"symbol": "NVDA", ...}, ...],
  "rejected": [{"row": 4, "symbol": "XYZQ", "reason": "unknown symbol"}, ...]
}
```

### 14.3 Snapshots and evaluations

```
GET    /portfolios/{id}/snapshots?limit=30           # list snapshot summaries
GET    /portfolios/{id}/snapshots/latest             # today's snapshot with position_evaluations embedded
GET    /portfolios/{id}/snapshots/{snapshot_id}      # a specific day
POST   /portfolios/{id}/refresh                      # trigger on-demand refresh; 202 with snapshot_id
GET    /snapshots/{snapshot_id}/status               # running|done|failed|partial + progress
GET    /positions/{position_id}/history?days=30      # bias trajectory
```

Progress response:

```json
{
  "status": "running",
  "phase": "evaluating_positions",   // fetching_prices | evaluating_positions | portfolio_agent | done
  "positions_total": 12,
  "positions_done": 7,
  "cache_hits": 3, "cache_misses": 4
}
```

### 14.4 Universe helpers

```
GET /universe/symbols?q=NV           # symbol autocomplete
GET /universe/sector?symbol=NVDA     # sector + industry for one symbol
```

### 14.5 Admin

```
GET /admin/evidence                  # v3 metrics
```

Returns:

- Active portfolios, total positions.
- Snapshots computed today, LLM calls today, cache hit rate.
- Digest emails sent, failures.
- Active users, revenue, testimonials.

## 15. UI pages

Next.js App Router.

### 15.1 Landing (`/`)

- Hero: "Every morning, we tell you what to pay attention to on the stocks you actually own."
- 15-second demo GIF: upload → dashboard → position card.
- Three tiles: (1) *your positions, not a generic watchlist,* (2) *multi-horizon read explained by six agents,* (3) *portfolio-wide risk mirror.*
- Pricing.
- Compliance line.
- CTA: "Try the demo portfolio."

### 15.2 Onboarding (`/onboarding`)

Steps:

1. Role (self-directed retail / long-term holder / investment club).
2. Portfolio create: name + timezone.
3. Upload CSV or paste rows. Preview + fix. Save.
4. First evaluation runs on-demand → transition into Dashboard.

### 15.3 Dashboard (`/dashboard`)

Layout: portfolio summary at top (§12) + position grid below (§11.1). Refresh button rate-limited per tier.

If multiple portfolios: portfolio picker at the top.

### 15.4 Position detail (`/positions/{position_id}`)

Full detail page per §11.2.

### 15.5 Portfolio settings (`/portfolios/{id}/settings`)

- Rename, timezone.
- Weight preset (balanced / aggressive / conservative).
- Email digest on/off + hour selector.
- Position table with edit / delete.
- CSV re-upload (merge or replace).
- Delete portfolio (double confirm).

### 15.6 History (`/portfolios/{id}/history`)

- Table of past snapshots (date, total value, day P/L, portfolio verdict).
- Click a row to view that day's snapshot (read-only).
- 30-day mini-chart of portfolio value.

### 15.7 Admin (`/admin`)

Evidence panel — v3 numbers, alert log, testimonials CRUD.

### 15.8 Demo portfolio (`/demo`)

Read-only demo portfolio with 8 well-known tickers. All agent outputs are pre-baked. Powers the landing GIF and lets prospects click through without signup.

## 16. Notifications — morning email digest

Uses `apps/api/app/services/email_alerts.py`. New template `morning_digest.html`.

### 16.1 Trigger

Cron per hour. For each portfolio where `email_digest_enabled = true`, if the local hour in the portfolio's timezone equals `email_digest_hour` and the latest snapshot for today exists, send.

### 16.2 Content

Subject: `Your portfolio brief — Jul 16, {portfolio_name}`

Body sections:

- **Portfolio at a glance:** total value, day P/L, verdict badge.
- **What changed since yesterday:** portfolio agent's one-line summary + up to 3 top-attention positions with the specific bias change.
- **Risk flags active today:** concentration / sector / macro / earnings cluster chips.
- **Positions to watch:** up to 5, sorted by attention score, with 1-line reason each.
- **Full report:** deep-link into `/dashboard`.
- Compliance footer.

### 16.3 Failure handling

Failed sends land in `alerts` with `status = failed`. Retry once. Show on `/admin` and on the user's own dashboard as a small banner.

## 17. Compliance

- Every position card, portfolio summary, and email includes:
  > *"Directional bias and factor analysis are research summaries generated by AI agents, not investment recommendations. This is not personalized financial advice. Past readings do not predict future price movement."*
- **Forbidden language:** buy, sell, trim, exit, hold as an action verb, "target price," "price target."
- **Allowed language:** bias, factor, risk, catalyst, "what to watch," "based on today's data."
- We do not ask for income, net worth, age, tax bracket, or risk tolerance. Cost basis is treated as user-supplied context, nothing more.
- No tax advice ever, including no "long-term capital gains" mentions in prescriptive framing. It's OK to display `acquired_date` and a "held for > 1 year" tag as a factual field, but never as a recommendation.
- Prompt-level guardrails: every agent's system prompt includes an "avoid action verbs" rule; a post-generation regex check strips any that slip through and logs an alert to admin.

Regulatory posture: **personalized advice risk is real but manageable.** We render bias per-position with the user's holdings context, which is closer to "opinion attached to your data" than "generic research." The absence of action verbs and the lack of income/risk-tolerance intake keep us on the education side of the line. Attorney review required before running scaled paid marketing.

## 18. Pricing / GTM

### 18.1 Pricing (test)

- **Free:** 1 portfolio, 10 positions, nightly evaluation, fallback agents, no email digest.
- **Personal ($19/mo):** 3 portfolios × 50 positions, live LLM agents, morning email, 3 on-demand refreshes/day, weight preset choice.
- **Investor ($39/mo):** 10 portfolios × 200 positions, 10 refreshes/day, PDF export of daily brief, week-over-week comparison, priority evaluation queue.

Payment: existing Stripe Payment Link.

### 18.2 GTM channels

- **Finance Twitter:** post daily anonymized "top attention position across our user base" (with permission) as a soft-sell hook. Screenshot of the portfolio agent verdict is the shareable artifact.
- **Personal-finance subreddits:** r/investing, r/stocks, r/dividends. Value post: "here's what a daily agent-driven review of a real 15-stock portfolio looks like" using a demo portfolio.
- **Newsletter partnerships:** offer 10 Substack finance writers a free Investor plan in exchange for a mention when they discuss portfolio construction.
- **Investment clubs:** cold email 20 university investing clubs offering an Investor plan for their group portfolio.
- **Content SEO:** the demo portfolio at `/demo` and any user-published portfolio card (opt-in) become indexable pages with strong long-tail queries.

### 18.3 Retention loop

The morning email *is* the retention loop. If we send a genuinely useful digest every day, users open the dashboard 3–4×/week. Metric: day-N retention on email open.

## 19. Success metrics (14-day submission target)

- **Product working:** onboarding → CSV upload → first evaluation in <3min, morning email delivered next day, day-over-day delta visible.
- **Users:** 150+ signups, 60+ uploaded ≥5 positions, 30+ came back on day 2.
- **Revenue:** 8+ paid subscribers or committed pilots.
- **Evidence:** 500+ position evaluations logged, 100+ portfolio snapshots, 50+ digest emails sent, 5+ testimonials, dashboard screenshot deck ready.

## 20. 14-day build sequence

Each day ends with a demo-able artifact.

### Day 1 — Data model + portfolio CRUD API

- Alembic migration for `portfolios`, `positions`, `portfolio_snapshots`, `position_evaluations`, `sector_metadata`.
- FastAPI routes for portfolio CRUD (§14.1).
- Position CRUD single-item (§14.2 non-bulk).
- Universe symbol autocomplete backed by a seeded ticker list.

**Ship criterion:** curl can create a portfolio and add/remove positions; validation errors are useful.

### Day 2 — CSV upload + bulk positions

- CSV parser + validator with per-row error reporting.
- Bulk endpoint (§14.2).
- Manual-entry table UI on the frontend.
- CSV template file at `public/portfolio-template.csv`.

**Ship criterion:** a user can upload a 15-row CSV and see accepted/rejected rows.

### Day 3 — Per-position pipeline call + snapshot skeleton

- New service `apps/api/app/services/portfolio_evaluator.py` orchestrating pipeline calls per position.
- Wire it to `run_signal_pipeline` from v1. Use existing agent modes (auto / live / fallback).
- Persist `portfolio_snapshots` + `position_evaluations` (single-horizon fusion only, using existing v1 fusion).
- On-demand refresh endpoint (§14.3).

**Ship criterion:** POST `/portfolios/{id}/refresh` returns a snapshot_id; GET the snapshot returns per-position bias.

### Day 4 — Multi-horizon fusion

- Extract fusion weights into per-horizon vectors (§9.3).
- Modify pipeline to call fusion three times or once with a multi-weight variant (prefer one shared pipeline run, three post-fusion computations to avoid triple LLM calls for the earlier agents).
- Persist `bias_1d/5d/20d` + confidences.
- Update the position card JSON contract.

**Ship criterion:** GET latest snapshot returns three bias fields per position.

### Day 5 — Day-over-day delta + attention score

- Load yesterday's evaluation from DB. Compute deltas (§9.4).
- Persist `bias_change_*`, `new_risk_flags`, `attention_score`.
- Add `card_summary` field: a one-sentence AI-written line highlighting what changed (or "no significant change").

**Ship criterion:** re-running two days in a row shows deltas on the second day's response.

### Day 6 — Portfolio metrics + sector metadata

- Implement `services/portfolio_metrics.py` (§10.1).
- Sector metadata fetcher (Finnhub profile2) + seed JSON (§10.3).
- Persist `metrics_json` on snapshot.

**Ship criterion:** snapshot JSON includes concentration, sector exposure, macro exposure, earnings cluster.

### Day 7 — Portfolio Agent

- New agent + prompt at `apps/agents/agents/portfolio_agent.py`, `apps/agents/prompts/portfolio_agent.md`.
- Input builder that summarizes positions into ≤1500 tokens for the LLM.
- Anti-hallucination validation: every cited ticker must be in the portfolio; every cited metric must exist in `metrics_json`.
- Persist `portfolio_agent_json`.

**Ship criterion:** on a 12-position demo portfolio with concentration = 68% in top-3, the agent's `verdict` is `attention_needed` and the concentration note names the specific tickers.

### Day 8 — Nightly cron + on-demand refresh with rate limits

- Cron entry at 05:30 ET runs all `email_digest_enabled` portfolios first, then the rest.
- Rate-limit table in `alerts` (or new `refresh_quotas` table). Per-tier limits enforced.
- Graceful failure per position (mark position eval as failed, snapshot as `partial`).

**Ship criterion:** cron runs on staging; failed positions are visible in admin.

### Day 9 — Dashboard (portfolio summary + position grid)

- `/dashboard` route with portfolio picker.
- Portfolio summary card per §12.
- Position card grid per §11.1 with sort options.
- Empty state + first-time onboarding CTA.

**Ship criterion:** live dashboard renders demo portfolio correctly.

### Day 10 — Position detail page + history chart

- `/positions/{id}` per §11.2.
- History endpoint (§14.3) + 30-day bias sparkline.
- "What changed since yesterday" section wired to `bias_change_*` + `new_risk_flags`.

**Ship criterion:** click a card, see full agent breakdown.

### Day 11 — Morning email digest

- HTML template `morning_digest.html`.
- Hourly cron picks portfolios whose local hour matches setting.
- Preview mode on `/portfolios/{id}/settings` to see today's would-be email.

**Ship criterion:** demo account receives a real email at the configured hour.

### Day 12 — Landing, onboarding polish, demo portfolio

- New `/` per §15.1.
- Demo portfolio seed + `/demo` route.
- Onboarding flow polish per §15.2.

**Ship criterion:** unauthenticated user can view demo dashboard; new user can sign up + upload CSV in <2min.

### Day 13 — Pricing gates + admin evidence + polish

- Free/Personal/Investor tier gates (position count, refresh rate, email digest, portfolio count).
- `/admin/evidence` per §14.5.
- Compliance footer everywhere. Regex guard for forbidden verbs.
- Rate-limit UX (button disabled with helpful message).

**Ship criterion:** tier limits enforced; admin evidence page screenshot-clean.

### Day 14 — GTM prep + demo video

- Payment link tested.
- Demo video (≤3min) walking through upload → dashboard → position detail → morning email.
- Seed 5 anonymized public portfolio screenshots for social.
- Submit.

**Ship criterion:** external tester signs up, uploads their real portfolio, gets a useful digest within 24h.

## 21. Risks and mitigations

### Risk: yfinance is unreliable at scale

Mitigation: cache aggressively; degrade to "price unavailable" cleanly. Post-hackathon: swap to Polygon or Twelve Data.

### Risk: Six LLM calls × 50 positions × daily = expensive

Mitigation: cache pipeline results per `(symbol, date)` so 15 users holding NVDA share the same LLM run. Also: the news/macro/fundamentals agent calls for the *same symbol on the same day* are shared across all users' portfolios. Estimated: for 100 users averaging 15 positions with 40 unique symbols across the whole user base, ~40 pipeline runs per day, not 1500.

### Risk: Personalized advice regulatory concern

Mitigation: §17 posture. No action verbs, no income intake, prompt guardrails, regex post-check, footer on every artifact. Attorney review before scaling paid.

### Risk: Users can't distinguish v3 from a stock-picking newsletter

Mitigation: onboarding requires uploading a real portfolio. The first dashboard the user ever sees is *their* holdings, not generic tickers. Emphasize "yours" copy throughout.

### Risk: Users add junk positions or fake portfolios to explore

Mitigation: fine, actually. Encourage a demo portfolio. Rate-limit refreshes on free tier.

### Risk: Multi-horizon confuses users

Mitigation: onboarding shows a 30-second explainer overlay the first time a user sees the position card. Weight-preset chooser abstracts the details. In-app "learn more" popovers everywhere.

### Risk: Nightly cron fails silently

Mitigation: admin evidence page shows snapshot success/failure counts and per-portfolio last-success timestamp. Alert if any portfolio has 2 consecutive failures.

### Risk: Nobody cares (validation gate)

Mitigation: hard gate at Day 11 — post the demo portfolio to r/investing with a screenshot of the morning digest. If < 30 real reactions and 0 signups within 48h, pivot back to v2 (strategy explainer) or shelve.

## 22. Migration plan

Same discipline as v2 — keep `main` working:

1. Days 1–5 on branch `v3/portfolio-core`. All new tables + new API endpoints; nothing removed.
2. Days 6–8 on branch `v3/pipeline`. Portfolio agent + cron. v1 routes still exist.
3. Days 9–11 on branch `v3/web`. New Next.js pages under `/v3/*`. v1 UI still runs at `/`.
4. Day 12 in one PR: swap `/` to v3 and delete v1 routes/pages. Keep migrations reversible.
5. Two migrations later, drop v1 tables.

## 23. Definition of done

A signed-in user can:

1. Onboard and upload a 10–15 position portfolio via CSV or manual entry.
2. See a dashboard with a portfolio summary (verdict, day P/L, risk flags) and position cards sorted by attention.
3. Click any position to see the multi-horizon bias, factors, news, macro, fundamentals, risk, and "what to watch."
4. Receive a morning digest email the next day with what changed on their portfolio.
5. Add/remove positions and get an immediate re-evaluation of just the changed positions.
6. Cancel their subscription (Stripe link).

The Portfolio Agent's outputs are grounded (every cited ticker is in the portfolio, every cited metric exists), and compliance guardrails (§17) are enforced by both prompt and post-generation check.

Deployed to a public URL with a working demo portfolio.
