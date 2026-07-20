# Day 14 GTM checklist

Ship gate items from `docs/spec-v3.md` Day 14, alongside the engineering release gate.

## Payment link

1. Set `NEXT_PUBLIC_PAYMENT_LINK` in `apps/web/.env.local` to a real Stripe Payment Link.
2. Restart web (`./signal stop && ./signal start`).
3. Open `/` → Pricing → **Upgrade with Stripe** (Personal/Investor).
4. Confirm Checkout opens and test mode completes (or live if intentional).

## Demo video script (≤3 minutes)

Record screen at 1080p. Suggested beats:

| Time | Beat |
|------|------|
| 0:00–0:20 | Landing `/` — hero + “Try the demo portfolio” |
| 0:20–0:50 | `/v3/demo` — summary verdict, attention cards, open one position |
| 0:50–1:20 | Sign up → `/v3/onboarding` — pick role, name portfolio, upload CSV |
| 1:20–2:10 | First evaluation progress → dashboard brief + position grid |
| 2:10–2:40 | Position detail — multi-horizon + what changed |
| 2:40–3:00 | Settings digest hour + note that morning email goes out next day |

Voiceover cue: emphasize research / bias / risk — never buy/sell language.

## Social screenshot seeds

Five anonymized portfolio frames live under `apps/web/public/gtm/`:

1. `01-dashboard-summary.svg` — portfolio verdict strip
2. `02-attention-grid.svg` — top attention cards
3. `03-position-detail.svg` — multi-horizon detail
4. `04-risk-flags.svg` — concentration / earnings chips
5. `05-morning-digest.svg` — email-style brief mock

Use on Finance Twitter / Reddit with compliance line from the landing footer.

## External tester path

1. Tester signs up → uploads 10–15 real positions in &lt;2 minutes.
2. First eval completes (&lt;3 minutes for that book size with cache).
3. Next morning: digest if Personal+ and SMTP configured.
4. Day-2: refresh and confirm deltas on attention cards.
