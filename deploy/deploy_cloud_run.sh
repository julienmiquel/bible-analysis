#!/usr/bin/env bash
set -euo pipefail

PROJECT_ID="${1:-${GCP_PROJECT_ID:-}}"
REGION="${REGION:-us-central1}"
SERVICE="${SERVICE:-bible-analysis}"
MAX_INSTANCES="${MAX_INSTANCES:-1}"

if [ -z "$PROJECT_ID" ]; then
  echo "Usage: $0 <GCP_PROJECT_ID>  (ou définir GCP_PROJECT_ID)" >&2
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$REPO_ROOT"

export CLOUDSDK_PYTHON="${CLOUDSDK_PYTHON:-python3}"
GCLOUD_BIN="$(command -v gcloud || true)"
if [ -z "$GCLOUD_BIN" ] && [ -x "$HOME/.local/google-cloud-sdk/bin/gcloud" ]; then
  GCLOUD_BIN="$HOME/.local/google-cloud-sdk/bin/gcloud"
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
HAS_DOMAIN_POLICY="$("$GCLOUD_BIN" resource-manager org-policies describe iam.allowedPolicyMemberDomains --project="$PROJECT_ID" --effective --format='value(listPolicy.allowedValues)' 2>/dev/null || true)"
REQUIRE_INVOKER_IAM="$("$GCLOUD_BIN" resource-manager org-policies describe run.managed.requireInvokerIam --project="$PROJECT_ID" --effective --format='value(booleanPolicy.enforced)' 2>/dev/null || true)"

AUTH_FLAGS=(--allow-unauthenticated)
BIND_ORG_INVOKER=0
if [ -n "$HAS_DOMAIN_POLICY" ]; then
  if [ "$REQUIRE_INVOKER_IAM" = "True" ] || [ "$REQUIRE_INVOKER_IAM" = "true" ]; then
    echo "  -> Org policy détectée (iam.allowedPolicyMemberDomains + requireInvokerIam) : déploiement authentifié pour le domaine."
    AUTH_FLAGS=(--no-allow-unauthenticated)
    BIND_ORG_INVOKER=1
  else
    echo "  -> Org policy iam.allowedPolicyMemberDomains détectée : utilisation de --no-invoker-iam-check."
    AUTH_FLAGS=(--no-allow-unauthenticated --no-invoker-iam-check)
  fi
fi

"$GCLOUD_BIN" run deploy "$SERVICE" \
  --project "$PROJECT_ID" \
  --region "$REGION" \
  --source . \
  --platform managed \
  "${AUTH_FLAGS[@]}" \
  --port 8080 \
  --cpu 1 \
  --memory 512Mi \
  --min-instances 0 \
  --max-instances "$MAX_INSTANCES" \
  --concurrency 40 \
  --cpu-throttling \
  --set-env-vars "BIBLE_DB_PATH=/data/bible_analysis.db,BIBLE_DB_IMMUTABLE=1" \
  --quiet

if [ "$BIND_ORG_INVOKER" = "1" ]; then
  ACTIVE_EMAIL="$("$GCLOUD_BIN" auth list --filter=status:ACTIVE --format='value(account)' 2>/dev/null | head -n1 || true)"
  ACTIVE_DOMAIN="${ACTIVE_EMAIL#*@}"
  if [ -n "$ACTIVE_DOMAIN" ] && [ "$ACTIVE_DOMAIN" != "$ACTIVE_EMAIL" ]; then
    "$GCLOUD_BIN" run services add-iam-policy-binding "$SERVICE" \
      --project "$PROJECT_ID" \
      --region "$REGION" \
      --member="domain:${ACTIVE_DOMAIN}" \
      --role="roles/run.invoker" \
      --quiet || "$GCLOUD_BIN" run services add-iam-policy-binding "$SERVICE" \
      --project "$PROJECT_ID" \
      --region "$REGION" \
      --member="user:${ACTIVE_EMAIL}" \
      --role="roles/run.invoker" \
      --quiet || true
  elif [ -n "$ACTIVE_EMAIL" ]; then
    "$GCLOUD_BIN" run services add-iam-policy-binding "$SERVICE" \
      --project "$PROJECT_ID" \
      --region "$REGION" \
      --member="user:${ACTIVE_EMAIL}" \
      --role="roles/run.invoker" \
      --quiet || true
  fi
fi

echo "[4/4] Nettoyage sécurisé des anciennes images Artifact Registry (préserve l'image active pour rester < 0,5 Go Free Tier)..."
IMAGE_REPO="$REGION-docker.pkg.dev/$PROJECT_ID/cloud-run-source-deploy/$SERVICE"
ACTIVE_IMAGE="$("$GCLOUD_BIN" run services describe "$SERVICE" \
  --project "$PROJECT_ID" \
  --region "$REGION" \
  --format='value(spec.template.spec.containers[0].image)' 2>/dev/null || true)"
ACTIVE_DIGEST="${ACTIVE_IMAGE##*@}"
IMAGES_JSON="$("$GCLOUD_BIN" artifacts docker images list "$IMAGE_REPO" \
  --project "$PROJECT_ID" \
  --include-tags \
  --format=json 2>/dev/null || echo '[]')"
OLD_DIGESTS="$(python3 -c '
import datetime as dt, json, sys
active = sys.argv[1]
items = json.loads(sys.argv[2] or "[]")
active_ts = None
for it in items:
    if it.get("version") == active and it.get("createTime"):
        active_ts = dt.datetime.fromisoformat(it["createTime"].replace("Z", "+00:00"))
        break
for it in items:
    ver = it.get("version", "")
    tags = it.get("tags") or []
    subj = (it.get("metadata") or {}).get("subjectDigest") or ""
    if not ver or ver == active or "latest" in tags or subj == active:
        continue
    if active_ts is not None and it.get("createTime"):
        ts = dt.datetime.fromisoformat(it["createTime"].replace("Z", "+00:00"))
        if abs((active_ts - ts).total_seconds()) <= 90:
            continue
    print(ver)
' "$ACTIVE_DIGEST" "$IMAGES_JSON" 2>/dev/null || true)"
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
