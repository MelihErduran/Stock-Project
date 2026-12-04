#!/usr/bin/env bash
# Print Stripe webhook + Payment Link checklist for production API URL.

set -euo pipefail

API_URL="${1:-${API_URL:-}}"
if [[ -z "$API_URL" ]]; then
  echo "Usage: ./stripe-checklist.sh https://your-api.run.app"
  exit 1
fi

API_URL="${API_URL%/}"

cat <<EOF
Stripe live-mode checklist for Signal OS
========================================

1. Webhook endpoint (Stripe Dashboard → Developers → Webhooks):
   ${API_URL}/webhooks/stripe

   Events: checkout.session.completed, customer.subscription.updated, customer.subscription.deleted

2. After creating webhook, set STRIPE_WEBHOOK_SECRET on Cloud Run and redeploy.

3. Payment Links — append after signup:
   ?client_reference_id=<user_uuid>&prefilled_email=user@example.com

4. Verify charge:
   curl -fsS ${API_URL}/health

5. Full guide: infra/gcp/README.md (Stripe webhook) and docs/v3-ops.md (plans)

EOF
