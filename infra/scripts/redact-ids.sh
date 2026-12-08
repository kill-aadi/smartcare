#!/usr/bin/env bash
# Replace the subscription ID and the owner's object ID in text (stdin → stdout) before it is posted
# anywhere public, such as a PR comment on this public repository.
set -euo pipefail
sed -e "s/${AZURE_SUBSCRIPTION_ID:?}/<subscription>/g" -e "s/${OWNER_OBJECT_ID:?}/<owner>/g"
