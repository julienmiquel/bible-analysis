#!/usr/bin/env bash
set -euo pipefail

PROJECT_ID="${1:-${GCP_PROJECT_ID:-}}"
REGION="${REGION:-us-central1}"
SERVICE="${SERVICE:-bible-analysis}"

if [ -z "$PROJECT_ID" ]; then
  echo "Usage: $0 <GCP_PROJECT_ID>  (ou définir GCP_PROJECT_ID)" >&2
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$REPO_ROOT"

export CLOUDSDK_PYTHON="${CLOUDSDK_PYTHON:-python3}"
GCLOUD_BIN="$(command -v gcloud || true)"
if [ -z "$GCLOUD_BIN" ] && [ -x "/home/claude/.local/google-cloud-sdk/bin/gcloud" ]; then
  GCLOUD_BIN="/home/claude/.local/google-cloud-sdk/bin/gcloud"
fi
if [ -z "$GCLOUD_BIN" ]; then
  echo "Erreur: gcloud introuvable." >&2
  exit 1
fi

DB_SRC="${BIBLE_DB_PATH:-/mnt/usb_vfat/bible-analysis/bible_analysis.db}"
SEED_DIR="$REPO_ROOT/deploy/seed"
SEED_GZ="$SEED_DIR/bible_analysis.db.gz"
mkdir -p "$SEED_DIR"

if [ -f "$DB_SRC" ]; then
  if [ ! -f "$SEED_GZ" ] || [ "$DB_SRC" -nt "$SEED_GZ" ]; then
    echo "[1/4] Compression de $DB_SRC -> $SEED_GZ..."
    gzip -c "$DB_SRC" > "${SEED_GZ}.tmp"
    mv "${SEED_GZ}.tmp" "$SEED_GZ"
  else
    echo "[1/4] Seed compressé déjà à jour: $SEED_GZ"
  fi
else
  echo "[1/4] Base locale absente : le Dockerfile reconstruira bible_analysis.db pendant le build Cloud Build."
fi

echo "[2/4] Activation des APIs Cloud Run, Cloud Build & Artifact Registry sur $PROJECT_ID..."
"$GCLOUD_BIN" services enable \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  artifactregistry.googleapis.com \
  --project "$PROJECT_ID" \
  --quiet

echo "[3/4] Déploiement Cloud Run Free Tier ($SERVICE @ $REGION)..."
"$GCLOUD_BIN" run deploy "$SERVICE" \
  --project "$PROJECT_ID" \
  --region "$REGION" \
  --source . \
  --platform managed \
  --allow-unauthenticated \
  --port 8080 \
  --cpu 1 \
  --memory 512Mi \
  --min-instances 0 \
  --max-instances 2 \
  --concurrency 40 \
  --cpu-throttling \
  --set-env-vars "BIBLE_DB_PATH=/data/bible_analysis.db,BIBLE_DB_IMMUTABLE=1" \
  --quiet

echo "[4/4] Nettoyage des anciennes images Artifact Registry (>1 digest pour rester < 0,5 Go Free Tier)..."
IMAGE_REPO="$REGION-docker.pkg.dev/$PROJECT_ID/cloud-run-source-deploy/$SERVICE"
OLD_DIGESTS="$("$GCLOUD_BIN" artifacts docker images list "$IMAGE_REPO" \
  --project "$PROJECT_ID" \
  --include-tags \
  --sort-by=~UPDATE_TIME \
  --format='value(version)' 2>/dev/null | tail -n +2 || true)"
for DIGEST in $OLD_DIGESTS; do
  "$GCLOUD_BIN" artifacts docker images delete "${IMAGE_REPO}@${DIGEST}" \
    --project "$PROJECT_ID" \
    --delete-tags \
    --quiet || true
done

SERVICE_URL="$("$GCLOUD_BIN" run services describe "$SERVICE" \
  --project "$PROJECT_ID" \
  --region "$REGION" \
  --format='value(status.url)')"
echo "[OK] Déployé sur Cloud Run Free Tier : $SERVICE_URL"
