#!/usr/bin/env bash
# Create or update the SmartCare demo in Azure: resource group, Bicep (infra/main.bicep), the Django
# secret key, the web image, then migrations. Safe to run again: it keeps the existing secret key.
#
#   bash infra/up.sh                      # build and push the image from this checkout
#   WEB_IMAGE=<acr>/smartcare-web:<sha> bash infra/up.sh   # reuse an image (CI's manual deploy)
#
# Who you are comes from `az` (or OWNER_OBJECT_ID / OWNER_PRINCIPAL_NAME / BUDGET_EMAIL when set,
# as in CI), so nothing personal is stored in the repo.
set -euo pipefail

cd "$(dirname "$0")/.."
RG="${AZURE_RESOURCE_GROUP:-rg-smartcare-demo}"
LOCATION="uksouth"

if ! az account show --output none 2>/dev/null; then
  echo "Log in first: az login" >&2
  exit 1
fi

output() { az deployment group show -g "$RG" -n main --query "properties.outputs.$1.value" -o tsv; }
deploy() {
  # Deployment name "main": the deploy workflow and run-job.sh read its outputs.
  az deployment group create -g "$RG" --name main --parameters infra/main.bicepparam --output none
}

echo "==> Resource group $RG ($LOCATION)"
az group create -n "$RG" -l "$LOCATION" --output none

if [ -z "${OWNER_OBJECT_ID:-}" ] || [ -z "${OWNER_PRINCIPAL_NAME:-}" ]; then
  read -r OWNER_OBJECT_ID OWNER_PRINCIPAL_NAME \
    < <(az ad signed-in-user show --query "[id, userPrincipalName]" -o tsv)
fi
# For a personal Microsoft account the UPN isn't a mailbox; the sign-in name is.
BUDGET_EMAIL="${BUDGET_EMAIL:-$(az account show --query user.name -o tsv)}"
GITHUB_PRINCIPAL_ID="${GITHUB_PRINCIPAL_ID:-$(az ad sp list --display-name smartcare-github \
  --query "[0].id" -o tsv 2>/dev/null || true)}"
# A budget's start date can't change once it exists: reuse it, or start a new one this month.
BUDGET_START_DATE="$(az consumption budget show --budget-name budget-smartcare-demo -g "$RG" \
  --query timePeriod.start -o tsv 2>/dev/null | cut -c1-10 || true)"
BUDGET_START_DATE="${BUDGET_START_DATE:-$(date -u +%Y-%m-01)}"
export OWNER_OBJECT_ID OWNER_PRINCIPAL_NAME BUDGET_EMAIL GITHUB_PRINCIPAL_ID BUDGET_START_DATE

echo "==> Core resources (registry, Key Vault, Postgres, storage, budget)"
DEPLOY_APPS=false deploy

KV="$(output keyVaultName)"
echo "==> Django secret key in $KV"
done_secret=""
for _ in $(seq 1 20); do
  if err="$(az keyvault secret show --vault-name "$KV" -n django-secret-key --output none 2>&1)"; then
    echo "    kept the existing key"
    done_secret=1
    break
  fi
  if grep -q "SecretNotFound" <<<"$err"; then
    # Through a pipe, so the key never appears in a command line or the terminal.
    if python3 -c 'import secrets; print(secrets.token_urlsafe(50), end="")' |
      az keyvault secret set --vault-name "$KV" -n django-secret-key --file /dev/stdin \
        --output none 2>/dev/null; then
      echo "    created a new key"
      done_secret=1
      break
    fi
  fi
  echo "    waiting for Key Vault access (new role assignments take a minute)..."
  sleep 15
done
[ -n "$done_secret" ] || { echo "Could not read or set django-secret-key in $KV" >&2; exit 1; }

if [ -z "${WEB_IMAGE:-}" ]; then
  ACR="$(output acrName)"
  LOGIN_SERVER="$(output acrLoginServer)"
  VERSION="$(git rev-parse --short HEAD)"
  [ -z "$(git status --porcelain)" ] || VERSION="$VERSION-dirty"
  WEB_IMAGE="$LOGIN_SERVER/smartcare-web:$VERSION"
  echo "==> Building and pushing $WEB_IMAGE"
  az acr login -n "$ACR" --output none
  docker buildx build --platform linux/amd64 --target prod --build-arg APP_VERSION="$VERSION" \
    -t "$WEB_IMAGE" --push backend
fi
export WEB_IMAGE

# Migrations run before the web app switches to new code. On the first run the job doesn't exist
# yet (it's created with the web app), and there's no running code to break.
if az containerapp job show -g "$RG" -n "$(output migrateJobName)" --output none 2>/dev/null; then
  echo "==> Migrations"
  bash infra/scripts/run-job.sh migrate "$WEB_IMAGE"
  migrated=1
fi

echo "==> Container Apps ($WEB_IMAGE)"
DEPLOY_APPS=true deploy

if [ -z "${migrated:-}" ]; then
  echo "==> Migrations"
  bash infra/scripts/run-job.sh migrate "$WEB_IMAGE"
fi

echo
echo "SmartCare is at $(output webUrl)"
echo "Seed demo data: bash infra/scripts/run-job.sh seed"
echo "Delete everything when done: bash infra/down.sh"
