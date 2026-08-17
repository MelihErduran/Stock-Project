# XPRIZE / Devpost submission pack — Signal OS

Minimum artifacts to pass eligibility for **Money & Financial Access**. Complete each section before submitting on Devpost.

## Checklist

| # | Artifact | File / location | Status |
|---|----------|-----------------|--------|
| 1 | GitHub access | [github-access.md](github-access.md) | ☐ |
| 2 | 3-minute video (public URL) | [video-script.md](video-script.md) | ☐ |
| 3 | Written narrative (500–1000 words) | [narrative.md](narrative.md) | ☐ |
| 4 | Revenue evidence (≥1 live Stripe charge) | [stripe-live-setup.md](stripe-live-setup.md) + screenshot | ☐ |
| 5 | P&L + expenses | [pnl-template.md](pnl-template.md) | ☐ |
| 6 | Production AI / agent logs | [ai-production-evidence.md](ai-production-evidence.md) | ☐ |
| 7 | Customer evidence (≥1 real person) | [customer-evidence.md](customer-evidence.md) | ☐ |

## Hard rules (must all be true)

- [ ] **≥1 Google Cloud product in production** — Cloud Run + Cloud Scheduler (see [infra/gcp/README.md](../../infra/gcp/README.md))
- [ ] **Public product URL** — `/v3/demo` loads without localhost
- [ ] **AI agents in production** — completed `evaluation_jobs` with live Gemini biases stored in `position_evaluations`
- [ ] **Real revenue** — Stripe live charge; `users.plan` updated via webhook
- [ ] **Real customer** — name, email, phone + proof of onboarding + one eval

## Public URLs (fill after deploy)

| Surface | URL |
|---------|-----|
| Landing | |
| Demo (no auth) | `/v3/demo` |
| API health | `/health` |
| Video (YouTube/Vimeo) | |
| GitHub repo | |

## Deploy order

1. [infra/gcp/deploy.sh](../../infra/gcp/deploy.sh) → public URL
2. [stripe-live-setup.md](stripe-live-setup.md) → one live charge
3. Recruit one customer → [customer-evidence.md](customer-evidence.md)
4. Trigger eval + capture logs → [ai-production-evidence.md](ai-production-evidence.md)
5. Record video, upload narrative/P&L, invite judges → submit

## Category

**Money & Financial Access** — AI research brief for holdings investors already own (not trading advice).
