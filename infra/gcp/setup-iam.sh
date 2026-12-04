#!/usr/bin/env bash
# Grant IAM roles for Cloud Build + Cloud Run deploy (run once per GCP project).
#
# Fixes errors like:
#   PERMISSION_DENIED on gcloud builds submit
#   PROJECT_NUMBER-compute@developer.gserviceaccount.com does not have storage.objects.get

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -f "$SCRIPT_DIR/.env" ]]; then
  # shellcheck disable=SC1091
  source "$SCRIPT_DIR/.env"
fi

: "${GCP_PROJECT:?Set GCP_PROJECT in infra/gcp/.env}"

PROJECT_NUMBER="$(gcloud projects describe "$GCP_PROJECT" --format='value(projectNumber)')"
USER_EMAIL="$(gcloud config get-value account 2>/dev/null)"

CLOUDBUILD_SA="${PROJECT_NUMBER}@cloudbuild.gserviceaccount.com"
COMPUTE_SA="${PROJECT_NUMBER}-compute@developer.gserviceaccount.com"

log() { printf 'setup-iam: %s\n' "$*"; }

bind() {
  local member="$1"
  local role="$2"
  log "grant $role → $member"
  gcloud projects add-iam-policy-binding "$GCP_PROJECT" \
    --member="$member" \
    --role="$role" \
    --quiet >/dev/null
}

log "Project $GCP_PROJECT (number $PROJECT_NUMBER)"

if [[ -n "$USER_EMAIL" && "$USER_EMAIL" != "(unset)" ]]; then
  bind "user:$USER_EMAIL" "roles/cloudbuild.builds.editor"
  bind "user:$USER_EMAIL" "roles/storage.admin"
  bind "user:$USER_EMAIL" "roles/run.admin"
  bind "user:$USER_EMAIL" "roles/iam.serviceAccountUser"
  bind "user:$USER_EMAIL" "roles/artifactregistry.admin"
  bind "user:$USER_EMAIL" "roles/cloudscheduler.admin"
fi

# Cloud Build must read uploaded source + push images
bind "serviceAccount:$CLOUDBUILD_SA" "roles/storage.admin"
bind "serviceAccount:$CLOUDBUILD_SA" "roles/artifactregistry.writer"
bind "serviceAccount:$CLOUDBUILD_SA" "roles/logging.logWriter"

# Default compute SA — Cloud Build uses this on many new GCP projects
bind "serviceAccount:$COMPUTE_SA" "roles/storage.admin"
bind "serviceAccount:$COMPUTE_SA" "roles/artifactregistry.writer"
bind "serviceAccount:$COMPUTE_SA" "roles/logging.logWriter"

log "Done. Wait ~30s, then: ./deploy.sh"
