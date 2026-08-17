# Demo video script (≤3 minutes)

Record at **1080p** on the **public production URL** (not localhost). Upload to YouTube (unlisted) or Vimeo and paste link in Devpost.

| Time | Beat | What to show |
|------|------|--------------|
| 0:00–0:20 | Hook | Landing `/` — “AI research brief for holdings you already own” |
| 0:20–0:45 | Demo | `/v3/demo` — portfolio verdict, attention cards, open one position |
| 0:45–1:15 | Signup | Create account → `/v3/onboarding` → CSV upload (10 symbols) |
| 1:15–2:00 | Paid eval | Upgrade via Stripe **or** show already-paid account → refresh → eval progress → dashboard with **agent bias/verdict** |
| 2:00–2:25 | Detail | Position detail — multi-horizon biases, risk flags, “what changed” |
| 2:25–2:50 | **Production proof** | GCP Cloud Logging **or** `/v3/admin/evidence` **or** `evaluation_jobs` screenshot |
| 2:50–3:00 | Close | Compliance line: research only, not investment advice |

## Voiceover cues

- Emphasize **research / bias / risk** — never “buy” or “sell.”
- Name **Google Cloud** (Cloud Run + Scheduler) and **Gemini agents** explicitly once.
- Mention **real Stripe payment** if shown on screen.

## Pre-flight

- [ ] Production URL loads; demo portfolio cached
- [ ] Test account has paid plan for live agents
- [ ] One eval already completed (re-run refresh on camera if fast enough)
- [ ] Logs/evidence tab open in second window for proof segment

Extended beats: [gtm-day14.md](../gtm-day14.md).
