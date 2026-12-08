#!/usr/bin/env bash
# Delete the SmartCare demo: the whole resource group, then purge its Key Vault so the next
# infra/up.sh can reuse the name (deleted vaults are otherwise kept for 7 days).
#   bash infra/down.sh [--yes]
set -euo pipefail

RG="${AZURE_RESOURCE_GROUP:-rg-smartcare-demo}"

if ! az account show --output none 2>/dev/null; then
  echo "Log in first: az login" >&2
  exit 1
fi
if [ "$(az group exists -n "$RG")" != "true" ]; then
  echo "$RG doesn't exist; nothing to delete."
  exit 0
fi

if [ "${1:-}" != "--yes" ]; then
  read -r -p "Delete $RG and everything in it? Type the name to confirm: " answer
  [ "$answer" = "$RG" ] || { echo "Cancelled."; exit 1; }
fi

KV="$(az keyvault list -g "$RG" --query "[0].name" -o tsv)"
echo "==> Deleting $RG (a few minutes)"
az group delete -n "$RG" --yes
if [ -n "$KV" ]; then
  echo "==> Purging Key Vault $KV"
  az keyvault purge -n "$KV" --output none
fi
echo "Deleted; nothing in $RG is billing now."
