#!/usr/bin/env bash
# Enable Google Cloud APIs required for minimum Signal OS deployment.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -f "$SCRIPT_DIR/.env" ]]; then
  # shellcheck disable=SC1091
  source "$SCRIPT_DIR/.env"
fi

: "${GCP_PROJECT:?Set GCP_PROJECT in infra/gcp/.env}"

gcloud services enable \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  artifactregistry.googleapis.com \
  cloudscheduler.googleapis.com \
  sqladmin.googleapis.com \
  secretmanager.googleapis.com \
  logging.googleapis.com \
  --project="$GCP_PROJECT"

echo "APIs enabled for project $GCP_PROJECT"
