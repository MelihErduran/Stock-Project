#!/usr/bin/env bash
# Smoke-check a deployed Signal OS stack (API + optional web).

set -euo pipefail

API_URL="${1:-${API_URL:-}}"
WEB_URL="${2:-${WEB_URL:-}}"

if [[ -z "$API_URL" ]]; then
  echo "Usage: API_URL=https://... [WEB_URL=https://...] ./verify-deployment.sh"
  echo "   or: ./verify-deployment.sh https://api-url https://web-url"
  exit 1
fi

API_URL="${API_URL%/}"
WEB_URL="${WEB_URL%/}"

check() {
  local label="$1"
  local url="$2"
  printf 'checking %s ... ' "$label"
  curl -fsS "$url" >/dev/null
  echo "ok"
}

check "API /health" "$API_URL/health"
check "API /ready" "$API_URL/ready"

if [[ -n "$WEB_URL" ]]; then
  check "Web landing" "$WEB_URL/"
  check "Web /v3/demo" "$WEB_URL/v3/demo"
fi

echo "Deployment smoke checks passed."
