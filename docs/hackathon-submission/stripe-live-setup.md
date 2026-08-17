# Live Stripe setup (≥1 real charge)

Signal OS billing is implemented in `apps/api/app/services/stripe_billing.py` and `POST /webhooks/stripe`.

## 1. Switch to live mode

In [Stripe Dashboard](https://dashboard.stripe.com):

1. Toggle **Test mode** off (live mode).
2. **Products** → create or reuse:
   - **Personal** — $19/mo (note Price ID)
   - **Investor** — $39/mo (note Price ID)
3. **Payment Links** → create live links for each tier.
   - Enable `client_reference_id` in link settings if available, or append `?client_reference_id=<user_uuid>` after signup.

## 2. Configure production env

On Cloud Run (via `infra/gcp/.env` + redeploy):

```bash
STRIPE_SECRET_KEY=sk_live_...
STRIPE_WEBHOOK_SECRET=whsec_...
STRIPE_PRICE_PERSONAL=price_...
STRIPE_PRICE_INVESTOR=price_...
```

Web build args:

```bash
NEXT_PUBLIC_PAYMENT_LINK_PERSONAL=https://buy.stripe.com/live_...
NEXT_PUBLIC_PAYMENT_LINK_INVESTOR=https://buy.stripe.com/live_...
```

## 3. Register webhook

**Developers → Webhooks → Add endpoint**

| Field | Value |
|-------|-------|
| URL | `https://YOUR-API-URL/webhooks/stripe` |
| Events | `checkout.session.completed`, `customer.subscription.updated`, `customer.subscription.deleted` |

Copy signing secret → `STRIPE_WEBHOOK_SECRET`, redeploy API.

## 4. Complete one charge

1. Sign up on **public** web URL (not localhost).
2. Note your user UUID (browser devtools → `/v3/me` or DB).
3. Open Payment Link with `?client_reference_id=<uuid>&prefilled_email=you@example.com`.
4. Complete checkout with a real card (founder card acceptable for eligibility).

## 5. Verify (required for submission)

- [ ] Stripe Dashboard → **Payments** shows succeeded charge (screenshot for Devpost)
- [ ] API logs: `stripe webhook` processed without error
- [ ] DB: `users.plan` = `personal` or `investor` for that user
- [ ] Dashboard shows live agents / higher refresh quota

Quick DB check:

```sql
SELECT email, plan, stripe_customer_id, stripe_subscription_id FROM users WHERE email = '...';
```

## 6. Revenue evidence upload

Export or screenshot:

- Stripe **Payments** list (redact full card numbers)
- Optional: bank deposit matching payout (if available within 90-day window)

Attach to Devpost **Revenue evidence** field and reference in [pnl-template.md](pnl-template.md).

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| Webhook 400 invalid signature | Wrong `STRIPE_WEBHOOK_SECRET`; use live endpoint secret |
| Plan stays `free` | Payment Link missing `client_reference_id`; or price ID not in `STRIPE_PRICE_*` |
| 503 on webhook | `STRIPE_SECRET_KEY` empty on Cloud Run |
