# P&L template (90-day window)

Fill for Devpost **Financials** upload. Amounts in USD. Include **marketing line even if $0**.

## Company

| Field | Value |
|-------|-------|
| Legal name | |
| Entity type | LLC / sole prop / other |
| Corporate ID (EIN etc.) | Attach if available |
| Period | May 19, 2026 – Aug 17, 2026 (adjust to your window) |

## Revenue

| Source | Amount | Evidence |
|--------|--------|----------|
| Stripe — Personal subscriptions | $ | Screenshot `docs/hackathon-submission/evidence/stripe-payments.png` |
| Stripe — Investor subscriptions | $ | |
| Other | $ | |
| **Total revenue** | **$** | |

## Expenses

| Category | Amount | Notes |
|----------|--------|-------|
| Google Cloud (Cloud Run, Scheduler, SQL) | $ | GCP billing export |
| Domain / DNS | $ | |
| Stripe fees | $ | ~2.9% + $0.30 per charge |
| Gemini API | $ | Google AI Studio / Cloud billing |
| Email (SMTP) | $ | |
| **Marketing & advertising** | **$0** | Required line — enter $0 if none |
| Other SaaS | $ | SnapTrade free tier, etc. |
| **Total expenses** | **$** | |

## Summary

| | Amount |
|---|--------|
| Gross revenue | $ |
| Total expenses | $ |
| Net | $ |

## Notes for judges

- First revenue from live Stripe Payment Links on Cloud Run production deploy (date: ___).
- AI operations cost dominated by Gemini API usage per nightly portfolio evaluation.
- No paid marketing spend during build period.

## Attachments

- [ ] Stripe payments screenshot (redacted)
- [ ] GCP billing summary (optional)
- [ ] Corporate formation doc (if applicable)
