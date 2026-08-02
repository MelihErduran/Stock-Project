# Post-MVP roadmap

Tracked items from [spec-v3.md](spec-v3.md) that are **explicitly out of MVP scope**.
Do not treat these as incomplete DoD — they ship after the core portfolio loop is stable.

| Item | Spec | Status | Notes |
|------|------|--------|-------|
| Broker linking (Plaid / SnapTrade) | §8.3 | Not started | Replace CSV/manual with linked brokerage holdings |
| Multiple tax lots | §8.4 | Not started | Per-lot cost basis + acquired dates |
| Screenshot OCR import | §8.3 | Not started | Mobile/desktop screenshot → positions |
| Full correlation matrix | §10.1 | Not started | MVP uses sector / mega-tech heuristics only |
| Replace yfinance | §21 | Not started | Polygon / Twelve Data (or similar) for market bars |
| Cross-user shared LLM cache | cost narrative | Not started | Today: per-machine disk cache under `.signal/portfolio_cache` |
| Attorney review | §17 | Process | Required before scaled paid marketing |
| Drop v1 DB tables | §22 step 5 | Deferred | UI routes retired first; keep tables until no read path remains |

## Suggested order after MVP

1. Market-data vendor swap (reliability / rate limits)
2. Broker link (biggest onboarding friction reduction)
3. Correlation matrix (deeper portfolio risk)
4. Multi-lot + OCR (power-user holdings fidelity)
5. Shared LLM cache (unit economics at scale)
