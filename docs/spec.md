# SignalOS — Productionizable MVP Specification

**Version:** 1.0  
**Date:** July 2, 2026  
**Owner:** Founder / Hackathon Lead  
**Primary implementer:** Student Developer  
**Hackathon category:** Money & Financial Access  

---

## 1. One-sentence product

SignalOS is an AI market-intelligence and paper-trading signal system that combines chart/volume signals, market news, Fed/macro events, company fundamentals, and risk controls into explainable, auditable research alerts for retail investors, finance educators, and trading communities.

---

## 2. What this is and is not

### This is

- A market research assistant.
- A paper-trading signal dashboard.
- An AI-generated market brief system.
- An explainability layer for technical + news + macro + fundamentals.
- A business that can sell subscriptions to finance educators, communities, and retail traders.

### This is not, for MVP

- Not a live auto-trading bot.
- Not personalized financial advice.
- Not a registered investment adviser product.
- Not a guarantee of market returns.
- Not a complex reinforcement-learning hedge-fund system.

The MVP should say **“research signal,” “paper trade,” “watchlist alert,” and “risk warning”**, not **“you must buy this stock.”**

---

## 3. Source-backed constraints

The hackathon requires a real business with real customers and revenue, operated by AI agents, using at least one Google Cloud product. The official XPRIZE page says the build period runs May 19 through Aug. 17, 2026, and judging emphasizes business viability, AI-native operations, and category impact.

Sources to review:

- XPRIZE Devpost rules: https://xprize.devpost.com/rules
- XPRIZE Devpost homepage: https://xprize.devpost.com/
- XPRIZE announcement: https://www.xprize.org/news/xprize-launches-hackathon-with-2-million-prize-pool-backed-by-google
- Google ADK: https://github.com/google/adk-python and https://adk.dev/
- TradingView webhooks: https://www.tradingview.com/support/solutions/43000529348-how-to-configure-webhook-alerts/
- TradingView Pine strategies: https://www.tradingview.com/pine-script-docs/concepts/strategies/
- SEC investor adviser definition: https://www.investor.gov/introduction-investing/getting-started/working-investment-professional/investment-advisers

---

## 4. Success target by hackathon deadline

By submission, the project should demonstrate:

1. A working product users can access.
2. AI agents running real workflows.
3. A Google Cloud deployment.
4. Real users.
5. At least some real revenue or paid pilots.
6. Evidence: screenshots, logs, Stripe/payment records, testimonials, demo video, and agent execution logs.

### Practical target

- 150+ waitlist/users.
- 25+ active beta users.
- 5–20 paying customers.
- $250–$2,000+ revenue is better than zero.
- 5+ testimonials.
- 100+ agent-generated signal runs logged.
- 20+ paper trades tracked.

---

## 5. Target customers

### Primary customer A: Finance educator / creator

Examples:

- YouTube finance creator.
- Substack writer.
- Discord trading-community owner.
- Investing class instructor.

Pain:

- Needs daily market content.
- Wants explanations, not just charts.
- Wants to save research time.

Offer:

- AI market brief for their community.
- Custom watchlist.
- Explainable signal cards.
- Weekly performance recap.

Price test:

- $99/month creator plan.
- $199/month white-label beta plan.

### Primary customer B: Active retail trader

Pain:

- Watches too many tickers.
- Misses news/macro context.
- Needs risk warnings.

Offer:

- Watchlist alerts.
- Explainable bullish/bearish/no-trade signals.
- Paper-trade tracking.

Price test:

- $19–$29/month.

### Primary customer C: Investment club / student finance club

Pain:

- Members need educational market summaries.
- They want to learn why signals happen.

Offer:

- Paper-trading dashboard.
- Agent debate view.
- Weekly learning report.

Price test:

- $49–$99/month group plan.

---

## 6. MVP scope

### Must-have features

1. User can enter a watchlist of tickers.
2. System receives or computes technical signals.
3. System runs AI agents for:
   - News.
   - Macro/Fed.
   - Fundamentals.
   - Risk.
   - Final signal fusion.
4. User sees a signal card:
   - Ticker.
   - Signal label.
   - Confidence score.
   - Why it fired.
   - Risk warning.
   - Invalidation condition.
   - Sources used.
5. User can mark a signal as a paper trade.
6. System tracks paper-trade performance.
7. System sends at least one notification type:
   - Email, Discord, or Telegram.
8. Admin can view agent logs and evidence.
9. Payment link exists.
10. Product is deployed and usable.

### Nice-to-have features

- Discord bot.
- Public signal leaderboard.
- Stripe customer portal.
- Export report as PDF.
- Multi-timeframe strategy scoring.
- Backtest comparison against SPY/QQQ.
- AI customer-support agent.

### Explicitly out of scope for first 14 days

- Live brokerage execution.
- Options strategies.
- Margin trading.
- Crypto leverage.
- Fully automated portfolio management.
- Mobile app.
- Complex reinforcement learning.
- Fine-tuning a custom financial LLM.

---

## 7. Product principles

1. **Explain first, signal second.** A user should understand why the system says bullish, bearish, neutral, or no-trade.
2. **Risk always visible.** Every signal needs a risk warning.
3. **Paper trading first.** Do not trade real money in the MVP.
4. **Evidence by default.** Every AI decision should be logged.
5. **Narrow watchlist.** Start with 10–25 tickers, not the entire market.
6. **Fast revenue.** Charge early for beta access or market briefs.
7. **No black-box magic.** The system should show agent outputs and source links.

---

## 8. Recommended technical stack

### Frontend

- Next.js or React.
- Tailwind CSS.
- Supabase Auth, Firebase Auth, or simple email magic link.

### Backend API

- Python FastAPI.
- REST endpoints.
- Pydantic models.
- Background tasks via Celery, Cloud Tasks, or Pub/Sub.

### Agent layer

- Google Agent Development Kit, Gemini, or Vertex AI/Gemini.
- Agents implemented as separate Python modules.
- Each agent returns structured JSON.

### Database

Start simple:

- Supabase Postgres, Cloud SQL Postgres, or Neon.

For analytics/evidence:

- BigQuery optional.

### Hosting

- Cloud Run for API and agent workers.
- Firebase Hosting or Vercel for frontend.
- Cloud Scheduler for recurring jobs.
- Secret Manager for API keys.
- Cloud Logging for logs.

### Market/data sources

Student should research best available options.

Likely options:

- TradingView alerts for technical events.
- SEC EDGAR for filings.
- News API, GDELT, Finnhub, Polygon, Twelve Data, Alpha Vantage, Financial Modeling Prep, or OpenBB.
- FRED / Federal Reserve / official economic calendars for macro.
- yfinance only for prototype, not reliable production.

---

## 9. High-level architecture

```text
[TradingView Pine Script]
        |
        | webhook JSON
        v
[FastAPI Webhook Receiver] ---> [Postgres: technical_signals]
        |
        v
[Signal Orchestrator / Job Queue]
        |
        +--> [News Agent]
        +--> [Macro/Fed Agent]
        +--> [Fundamentals Agent]
        +--> [Risk Agent]
        +--> [Technical Agent]
        |
        v
[Signal Fusion Agent]
        |
        v
[Postgres: signal_runs, agent_outputs]
        |
        +--> [Dashboard]
        +--> [Email/Discord Alerts]
        +--> [Paper Trading Tracker]
        +--> [Admin Evidence Dashboard]
```

---

## 10. Repository structure

```text
signalos/
  README.md
  .env.example
  docker-compose.yml

  apps/
    web/
      package.json
      src/
        app/
        components/
        lib/
        pages/

    api/
      pyproject.toml
      app/
        main.py
        config.py
        db.py
        auth.py
        routes/
          health.py
          webhooks.py
          signals.py
          watchlists.py
          paper_trades.py
          admin.py
        services/
          signal_fusion.py
          notifications.py
          pricing.py
        models/
          schemas.py
          db_models.py
        tests/

    agents/
      pyproject.toml
      agents/
        base.py
        technical_agent.py
        news_agent.py
        macro_agent.py
        fundamentals_agent.py
        risk_agent.py
        fusion_agent.py
        report_writer_agent.py
        evidence_agent.py
      prompts/
        news_agent.md
        macro_agent.md
        fundamentals_agent.md
        risk_agent.md
        fusion_agent.md
      tests/

    pine/
      signalos_technical_layer.pine
      README.md

  infra/
    cloudrun/
    terraform_optional/
    deployment_notes.md

  docs/
    product_spec.md
    architecture.md
    customer_discovery.md
    compliance_notes.md
    demo_script.md
```

---

## 11. Core data objects

### 11.1 User

```json
{
  "id": "uuid",
  "email": "founder@example.com",
  "role": "retail_trader | educator | admin",
  "plan": "free | beta | creator | admin",
  "created_at": "timestamp"
}
```

### 11.2 Watchlist item

```json
{
  "id": "uuid",
  "user_id": "uuid",
  "symbol": "NVDA",
  "asset_type": "stock",
  "timeframe": "1D",
  "active": true
}
```

### 11.3 Technical signal

```json
{
  "id": "uuid",
  "symbol": "NVDA",
  "source": "tradingview",
  "timeframe": "1D",
  "technical_score": 78,
  "trend_score": 1,
  "momentum_score": 1,
  "volume_score": 1,
  "relative_volume": 2.4,
  "atr": 12.5,
  "signal": "bullish",
  "bar_time": "timestamp",
  "received_at": "timestamp"
}
```

### 11.4 Agent output

```json
{
  "id": "uuid",
  "signal_run_id": "uuid",
  "agent_name": "news_agent",
  "symbol": "NVDA",
  "score": 62,
  "confidence": 0.71,
  "summary": "Recent company news is mildly positive.",
  "risks": ["Sentiment may reverse after earnings."],
  "sources": [
    {"title": "Source title", "url": "https://...", "published_at": "timestamp"}
  ],
  "raw_json": {},
  "created_at": "timestamp"
}
```

### 11.5 Final signal run

```json
{
  "id": "uuid",
  "symbol": "NVDA",
  "final_score": 72,
  "signal_label": "cautious_bullish",
  "confidence": 0.68,
  "explanation": "Trend and volume are positive, but macro risk is elevated.",
  "risk_level": "medium",
  "invalidation_condition": "Close below 50-day EMA or negative earnings guidance.",
  "recommended_mode": "paper_trade_only",
  "created_at": "timestamp"
}
```

### 11.6 Paper trade

```json
{
  "id": "uuid",
  "user_id": "uuid",
  "signal_run_id": "uuid",
  "symbol": "NVDA",
  "direction": "long",
  "entry_price": 125.50,
  "entry_time": "timestamp",
  "exit_price": null,
  "exit_time": null,
  "status": "open",
  "pnl_percent": null
}
```

---

## 12. Database tables

Minimum tables:

```sql
users
watchlists
technical_signals
signal_runs
agent_outputs
paper_trades
alerts
feedback
evidence_snapshots
payments
```

### Notes for student

- Use migrations.
- Add indexes on `symbol`, `created_at`, `user_id`, and `signal_run_id`.
- Store raw agent JSON for evidence.
- Do not store API secrets in the database.

---

## 13. API endpoints

### 13.1 Health

```http
GET /health
```

Returns:

```json
{"status": "ok"}
```

### 13.2 TradingView webhook

```http
POST /webhooks/tradingview
```

Body:

```json
{
  "secret": "shared-secret",
  "symbol": "NVDA",
  "timeframe": "1D",
  "signal": "bullish",
  "technical_score": 78,
  "trend_score": 1,
  "momentum_score": 1,
  "volume_score": 1,
  "relative_volume": 2.4,
  "bar_time": "2026-07-03T20:00:00Z"
}
```

Behavior:

1. Validate secret.
2. Validate symbol.
3. Store technical signal.
4. Start signal-run job.
5. Return `202 Accepted`.

### 13.3 Latest signals

```http
GET /signals/latest?symbols=NVDA,AAPL,SPY
```

Returns latest final signal cards.

### 13.4 Signal detail

```http
GET /signals/{signal_run_id}
```

Returns:

- Final signal.
- All agent outputs.
- Sources.
- Paper trade status.

### 13.5 Watchlist

```http
GET /watchlists
POST /watchlists
DELETE /watchlists/{id}
```

### 13.6 Paper trade

```http
POST /paper-trades
GET /paper-trades
PATCH /paper-trades/{id}/close
```

### 13.7 Admin evidence

```http
GET /admin/evidence
```

Returns:

- Agent runs by day.
- Signals generated.
- Alerts sent.
- Active users.
- Revenue total.
- Testimonials/feedback count.

---

## 14. Agent specifications

All agents must return structured JSON. No agent should return only prose.

### 14.1 Base agent output contract

```json
{
  "agent_name": "news_agent",
  "symbol": "NVDA",
  "score": 0,
  "confidence": 0.0,
  "summary": "",
  "positive_factors": [],
  "negative_factors": [],
  "risk_flags": [],
  "sources": [],
  "needs_human_review": false
}
```

Scores should be normalized to:

```text
-100 = very bearish
0    = neutral
+100 = very bullish
```

Confidence:

```text
0.00 = no confidence
1.00 = high confidence
```

### 14.2 Technical Agent

Input:

- TradingView webhook data.
- Recent price/volume data if available.

Responsibilities:

- Normalize technical score.
- Detect trend direction.
- Detect relative volume spike.
- Detect momentum confirmation.
- Estimate technical invalidation level.

Output example:

```json
{
  "agent_name": "technical_agent",
  "symbol": "NVDA",
  "score": 74,
  "confidence": 0.78,
  "summary": "Trend, momentum, and relative volume are positive.",
  "positive_factors": ["EMA trend positive", "MACD positive", "Relative volume above 2x"],
  "negative_factors": [],
  "risk_flags": ["Signal depends on close above breakout level"],
  "sources": [{"title": "TradingView webhook", "url": null}],
  "needs_human_review": false
}
```

Student research task:

- Compare EMA, RSI, MACD, Supertrend, ATR, Bollinger Bands, VWAP, and relative-volume breakout signals.
- Decide which 3–5 indicators should be in MVP.
- Document why.

### 14.3 News Agent

Input:

- Recent news articles for ticker/company.
- Optional social/news sentiment.

Responsibilities:

- Summarize relevant news.
- Score sentiment.
- Detect catalysts.
- Ignore stale or irrelevant news.
- Provide source links.

Catalyst types:

```text
earnings
product_launch
regulatory
lawsuit
management_change
analyst_rating
macro_sensitive
merger_acquisition
none
```

Student research task:

- Compare news providers.
- Decide whether to use OpenBB, Finnhub, GDELT, NewsAPI, Financial Modeling Prep, or another source.
- Build a freshness rule: ignore old news unless still relevant.

### 14.4 Macro/Fed Agent

Input:

- FOMC calendar.
- CPI/PCE/jobs dates.
- Interest-rate/yield movement if available.
- Broad market ETF state: SPY, QQQ, IWM, TLT, DXY if available.

Responsibilities:

- Detect high-risk macro windows.
- Score risk-on / risk-off regime.
- Warn if a signal occurs near a major macro event.

Output labels:

```text
risk_on
neutral
risk_off
event_risk_high
```

Student research task:

- Find official macro event sources.
- Decide which events should trigger no-trade or lower-confidence windows.
- Research whether macro events matter differently for tech, banks, energy, crypto, and small caps.

### 14.5 Fundamentals Agent

Input:

- Recent financial metrics.
- Earnings date.
- Revenue growth.
- EPS trend.
- Margins.
- Debt/cash.
- Valuation multiples if available.

Responsibilities:

- Produce quality score.
- Detect deteriorating fundamentals.
- Detect earnings-date risk.
- Avoid pretending fundamentals are updated daily.

Student research task:

- Compare fundamental data providers.
- Decide MVP fields.
- Research which metrics matter per sector.

### 14.6 Risk Agent

Input:

- Technical signal.
- Volatility/ATR.
- Macro event risk.
- News uncertainty.
- Earnings proximity.
- Liquidity/volume.

Responsibilities:

- Apply risk penalty.
- Decide whether to cap confidence.
- Decide whether to mark signal as “no-trade / watch only.”
- Generate plain-English risk note.

Risk rules:

```text
If earnings within 48 hours: cap confidence at 0.60.
If FOMC decision within 24 hours: cap confidence at 0.55.
If relative volume is low: reduce score.
If agent disagreement is high: mark as cautious.
If source quality is weak: needs_human_review = true.
```

Student research task:

- Define risk rules and backtest how often they avoid bad trades.
- Research ATR-based stops and volatility-adjusted position sizing.

### 14.7 Signal Fusion Agent

Input:

- Technical Agent output.
- News Agent output.
- Macro Agent output.
- Fundamentals Agent output.
- Risk Agent output.

Responsibilities:

- Combine scores.
- Generate final signal label.
- Generate explanation.
- Generate invalidation condition.
- Generate paper-trade suggestion.

Baseline formula:

```text
final_score =
  0.30 * technical_score
+ 0.20 * news_score
+ 0.15 * fundamentals_score
+ 0.15 * macro_score
- 0.20 * risk_penalty
```

Signal labels:

```text
+70 to +100  = strong_bullish
+35 to +69   = cautious_bullish
-34 to +34   = neutral
-69 to -35   = cautious_bearish
-100 to -70  = strong_bearish
special      = high_risk_no_trade
```

Student research task:

- Test several weighting schemes.
- Compare equal-weight voting vs weighted scoring vs rule-based overrides.
- Document the final choice.

### 14.8 Report Writer Agent

Input:

- Final signal.
- Agent outputs.

Responsibilities:

- Convert structured signal into clean human language.
- Produce dashboard copy.
- Produce daily email/Discord brief.

Output example:

```text
NVDA: Cautious Bullish, 72% confidence.

Why it fired:
- Technical trend is positive.
- Relative volume is elevated.
- News sentiment is mildly positive.

Risk:
- FOMC risk is elevated this week.
- Use paper-trade mode only.

Invalidation:
- Signal weakens if price closes below the 50-day EMA or negative news appears.
```

---

## 15. Pine Script technical layer

Purpose:

- Generate technical/volume signals on TradingView.
- Backtest simple strategies.
- Send webhook payloads to backend.

Minimum indicators:

- EMA fast/slow trend.
- RSI momentum.
- MACD momentum.
- Relative volume.
- ATR for volatility.

Minimum output:

```json
{
  "secret": "SHARED_SECRET",
  "symbol": "{{ticker}}",
  "timeframe": "{{interval}}",
  "signal": "bullish",
  "technical_score": 78,
  "trend_score": 1,
  "momentum_score": 1,
  "volume_score": 1,
  "relative_volume": 2.4,
  "atr": 12.5
}
```

Student research task:

- Study open-source Pine strategies.
- Identify 3 strategies to borrow ideas from.
- Do not copy code blindly; understand licensing.
- Document what each strategy contributes.

---

## 16. Dashboard specification

### Page 1: Landing page

Must include:

- Product headline.
- Problem statement.
- Demo screenshot or mockup.
- Pricing/waitlist/payment link.
- Disclaimer: educational research and paper trading only.

### Page 2: User dashboard

Cards:

```text
Today’s Signals
Watchlist
Open Paper Trades
Latest Market Brief
Risk Alerts
```

### Page 3: Signal detail page

Must show:

```text
Ticker
Final signal
Confidence
Agent vote table
Why it fired
Risk warning
Invalidation condition
Sources
Paper-trade button
```

### Page 4: Paper portfolio

Must show:

```text
Open paper trades
Closed paper trades
P/L percentage
Benchmark comparison
Win/loss count
Average holding period
```

### Page 5: AI operations / evidence dashboard

Must show:

```text
Agent runs today
Signals generated
News articles analyzed
Risk blocks triggered
Alerts sent
Active users
Revenue total
Feedback/testimonials
```

This page is very important for the hackathon submission.

---

## 17. Notification specification

Implement one channel first.

### Option A: Email

Fastest for MVP.

Daily email:

```text
Subject: Today’s AI Market Signals — July 8

Top Signals:
1. NVDA — Cautious Bullish — 72%
2. SPY — Neutral — 51%
3. TSLA — High Risk / Watch Only — 44%

Macro note:
FOMC risk is elevated this week.
```

### Option B: Discord

Best for finance communities.

Message format:

```text
🚦 NVDA: Cautious Bullish — 72%

Why:
• Trend positive
• Volume spike
• News mildly positive

Risk:
• Macro event risk elevated
• Paper trade only
```

Student research task:

- Decide whether email or Discord gets faster customer adoption.
- Implement one first.

---

## 18. Compliance and safety rules

This product should avoid personalized advice in MVP.

Required product language:

```text
This is educational market research and paper-trading analysis, not personalized financial advice. Do not trade solely based on these signals.
```

Required behavior:

- Do not ask for user net worth, income, age, or personal portfolio for recommendations.
- Do not provide individualized position sizes based on user finances.
- Do not execute real trades.
- Do not guarantee returns.
- Always include risk warning.
- Always include paper-trading-first framing.
- Show sources and uncertainty.

Student research task:

- Research investment adviser rules.
- Research what language creates regulatory risk.
- Prepare a short compliance memo for the founder.
- Founder should consult a qualified attorney before scaling paid securities-specific recommendations.

---

## 19. Testing plan

### Unit tests

Test:

- Score normalization.
- Signal label mapping.
- Risk override rules.
- JSON validation.
- API validation.

### Integration tests

Test:

1. TradingView-style webhook payload arrives.
2. API stores technical signal.
3. Agent job starts.
4. Agents produce outputs.
5. Fusion agent creates final signal.
6. Dashboard displays final signal.
7. Notification sends.
8. Paper trade can be opened.

### Agent evaluation tests

Create 20 historical market scenarios.

For each scenario, test:

- Did the agent use relevant sources?
- Did it avoid unsupported claims?
- Did it include uncertainty?
- Did it produce valid JSON?
- Did it avoid personalized advice?

### Backtest / paper-trade tests

Track:

- Signal return after 1 day, 5 days, 20 days.
- Max drawdown.
- Win rate.
- Average win / average loss.
- Performance vs SPY/QQQ.

Student research task:

- Pick the most honest performance metrics.
- Avoid cherry-picking.
- Document limitations.

---

## 20. Observability and evidence

Log every run.

Minimum log fields:

```json
{
  "run_id": "uuid",
  "symbol": "NVDA",
  "started_at": "timestamp",
  "completed_at": "timestamp",
  "agents_called": ["technical", "news", "macro", "fundamentals", "risk", "fusion"],
  "final_signal": "cautious_bullish",
  "final_score": 72,
  "alerts_sent": 3,
  "errors": []
}
```

Evidence to save weekly:

- Screenshots of dashboard.
- Screenshots of agent logs.
- Payment screenshots.
- User testimonials.
- Demo videos.
- Usage metrics.
- Signal performance exports.

---

## 21. Security requirements

Minimum:

- Use HTTPS.
- Store secrets in Google Secret Manager or environment variables.
- Do not commit `.env` files.
- Validate TradingView webhook secret.
- Rate-limit webhook endpoint.
- Validate symbols and numeric ranges.
- Use authentication for dashboard.
- Admin pages must require admin role.

Webhook security:

- Include shared secret in webhook JSON body or URL token.
- Reject missing/invalid secrets.
- Log invalid attempts.

---

## 22. Deployment plan

### Local development

```text
Frontend: localhost:3000
API: localhost:8000
Postgres: docker-compose
Agent worker: local Python process
```

### Production MVP

```text
Frontend: Vercel or Firebase Hosting
API: Google Cloud Run
Agents: Cloud Run worker or same API service initially
Database: Cloud SQL Postgres or Supabase
Scheduler: Cloud Scheduler
Secrets: Secret Manager
Logs: Cloud Logging
AI: Gemini / Vertex AI / Google ADK
```

Do not over-engineer infrastructure during the first two weeks.

---

## 23. Two-week build plan for student

### Day 1 — Project setup

Deliverables:

- GitHub repo.
- README.
- Basic FastAPI app.
- Basic Next.js app.
- Database connected.
- `.env.example`.
- `/health` endpoint.

Acceptance criteria:

- App runs locally.
- API returns `{"status":"ok"}`.
- Student can create a database migration.

### Day 2 — Data model and dashboard shell

Deliverables:

- Tables created.
- Dashboard shell.
- Watchlist page.
- Mock signal cards.

Acceptance criteria:

- User can see fake watchlist and fake signal card.

### Day 3 — TradingView webhook receiver

Deliverables:

- `POST /webhooks/tradingview`.
- Payload validation.
- Store technical signal.
- Simple admin view of received webhooks.

Acceptance criteria:

- Student can use curl/Postman to send a fake webhook.
- Signal appears in database and dashboard.

### Day 4 — Pine Script prototype

Deliverables:

- Pine script with EMA, RSI, MACD, relative volume.
- JSON alert string.
- Strategy/backtest mode if feasible.

Acceptance criteria:

- Pine script displays buy/sell/neutral markers.
- Alert payload format is documented.

### Day 5 — Technical Agent + Fusion v0

Deliverables:

- Technical Agent converts webhook into structured score.
- Fusion Agent creates final signal using only technical data.

Acceptance criteria:

- Dashboard shows real final signal from webhook.

### Day 6 — News Agent

Deliverables:

- Pull recent news from chosen provider.
- Summarize and score sentiment.
- Store agent output with sources.

Acceptance criteria:

- Signal detail page shows News Agent output.

### Day 7 — Macro/Fed Agent

Deliverables:

- Add macro event source or manually seeded event calendar.
- Detect high-risk dates.
- Add macro score to final signal.

Acceptance criteria:

- Signal detail page shows macro risk warning.

### Day 8 — Fundamentals Agent

Deliverables:

- Fetch basic fundamentals or manually seed fundamentals for MVP tickers.
- Score quality/valuation risk.

Acceptance criteria:

- Signal detail page shows fundamentals summary.

### Day 9 — Risk Agent

Deliverables:

- Risk override rules.
- Confidence caps.
- No-trade label.

Acceptance criteria:

- Earnings/FOMC/high-volatility scenario can trigger “high risk / watch only.”

### Day 10 — Signal detail page

Deliverables:

- Agent vote table.
- Explanation.
- Sources.
- Risk warning.
- Invalidation condition.

Acceptance criteria:

- A user can understand why a signal fired in under 30 seconds.

### Day 11 — Paper trading

Deliverables:

- Open paper trade from signal.
- Track entry price/time.
- Show open trades.
- Close trade manually.

Acceptance criteria:

- User can paper trade one signal.

### Day 12 — Notifications

Deliverables:

- Daily email or Discord alert.
- Notification log.

Acceptance criteria:

- Founder receives a real alert from the system.

### Day 13 — Evidence/admin dashboard

Deliverables:

- Agent runs count.
- Signals count.
- Alerts count.
- User count.
- Revenue manually entered or Stripe-integrated.

Acceptance criteria:

- Founder can screenshot AI operations evidence for submission.

### Day 14 — Beta polish

Deliverables:

- Landing page.
- Payment link.
- Onboarding form.
- Demo account.
- Bug fixes.

Acceptance criteria:

- A real beta user can sign up, add tickers, see signals, and receive at least one alert.

---

## 24. Customer/revenue plan while student builds

Founder should do this in parallel.

Daily minimum:

- Send 20 outreach messages.
- Book 2 demo calls.
- Post 1 public build update.
- Ask for 1 testimonial or objection.

Target customers:

- Finance Discord admins.
- Substack finance writers.
- YouTube finance educators.
- Investing clubs.
- Retail traders.

Beta message:

```text
I’m building an AI market-signal dashboard for the XPRIZE Google hackathon. It combines technical signals, news, Fed/macro events, fundamentals, and risk warnings into explainable paper-trading alerts. I’m looking for early users this week. Would you try it and give feedback?
```

Paid ask:

```text
I’m offering early beta access for $29/month for individuals and $99/month for creators/communities. You’ll get daily AI market briefs, custom watchlist alerts, and paper-trading performance tracking.
```

---

## 25. Open-source research assignments

Student should research and summarize:

1. Existing Pine Script strategy repos.
2. Weighted technical signal systems.
3. Volume breakout scanners.
4. TradingView webhook best practices.
5. Financial news APIs.
6. SEC EDGAR data access.
7. Google ADK agent examples.
8. Prompt-evaluation methods for financial reasoning.
9. Backtesting pitfalls and overfitting.
10. Investment-advice compliance boundaries.

Student should produce short notes:

```text
Repo/API studied:
What it does:
What we can reuse conceptually:
License concerns:
Risk/limitation:
Recommendation:
```

---

## 26. Definition of done for MVP

The MVP is done when:

- A user can sign up.
- A user can add at least one ticker.
- The system can receive or generate a technical signal.
- At least 4 agents run.
- Final signal appears on dashboard.
- Signal includes explanation, risk, sources, and confidence.
- User can open a paper trade.
- User can receive an alert.
- Admin can view logs/evidence.
- Payment link exists.
- Product is deployed.

---

## 27. Hackathon submission checklist

Before submission:

- Demo video under 3 minutes.
- Product URL works.
- Demo account works.
- GitHub repo is clean.
- README explains setup.
- Screenshots are included.
- AI agent architecture diagram is included.
- Revenue/user evidence is organized.
- Agent logs are shown.
- Customer testimonials are shown.
- Compliance disclaimer is visible.
- No live trading claim unless actually built and legally reviewed.

---

## 28. Demo video script

```text
0:00–0:20 Problem
Retail investors are overwhelmed by charts, news, macro events, and risk. Most tools either show raw data or give unexplained signals.

0:20–0:50 Product
SignalOS combines technicals, news, Fed/macro, fundamentals, and risk into explainable paper-trading signals.

0:50–1:30 Live demo
Show watchlist, signal card, agent vote table, explanation, risk warning, and sources.

1:30–2:00 AI-native operations
Show agent logs: News Agent, Macro Agent, Risk Agent, Fusion Agent, Report Writer Agent.

2:00–2:30 Business traction
Show users, paid customers, testimonials, and alerts sent.

2:30–3:00 Impact
SignalOS helps everyday investors and educators understand market signals without needing institutional tools.
```

---

## 29. Major risks and mitigations

### Risk: Regulatory/investment-advice issue

Mitigation:

- Paper trading only.
- Educational language.
- No personalized portfolio advice.
- No live trade execution.
- Legal review before scaling.

### Risk: Bad or hallucinated AI claims

Mitigation:

- Source links required.
- Structured outputs.
- Confidence scores.
- Human review flag.
- Store raw inputs and outputs.

### Risk: Overfitting

Mitigation:

- Use simple baseline first.
- Track forward paper trades.
- Compare to SPY/QQQ.
- Do not advertise returns based only on backtests.

### Risk: Too many features

Mitigation:

- Build only watchlist, signal card, agents, paper trade, alerts, evidence.

### Risk: Data-provider instability

Mitigation:

- Abstract providers behind service classes.
- Cache raw data.
- Provide fallback manual seed data for demo.

---

## 30. First implementation priorities

Build in this exact order:

1. Dashboard shell with fake data.
2. Webhook receiver.
3. Technical score.
4. Fusion score.
5. News agent.
6. Macro agent.
7. Risk agent.
8. Signal detail page.
9. Paper trade tracker.
10. Notifications.
11. Evidence dashboard.
12. Payment/onboarding.

Do not build advanced ML until this works.

---

## 31. Final recommendation

The student should optimize for a believable, working, evidence-rich product, not a perfect trading algorithm.

The hackathon-winning story is:

> We built an AI-operated financial research business that helps everyday investors and finance educators understand market signals through explainable paper-trading alerts, using Google Cloud agents, real user workflows, and real revenue evidence.

