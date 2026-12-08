#!/usr/bin/env bash
# After a deploy: wait until the app reports the expected version, then check the home page.
# A scaled-to-zero app can take a minute or more to wake, and an old revision may answer first,
# so only the expected version counts.
#   scripts/smoke-url.sh <base-url> <version>     (SMOKE_TIMEOUT seconds, default 180)
set -euo pipefail

URL="${1:?usage: smoke-url.sh <base-url> <version>}"
VERSION="${2:?usage: smoke-url.sh <base-url> <version>}"
TIMEOUT="${SMOKE_TIMEOUT:-180}"

last=""
deadline=$((SECONDS + TIMEOUT))
while [ "$SECONDS" -lt "$deadline" ]; do
  last="$(curl -sS --max-time 30 "$URL/healthz" 2>&1 || true)"
  got="$(python3 -c 'import json, sys
try:
    print(json.loads(sys.argv[1]).get("version", ""))
except ValueError:
    print("")' "$last")"
  if [ "$got" = "$VERSION" ]; then
    echo "/healthz reports $VERSION"
    curl -fsS --max-time 30 -o /dev/null "$URL/" || { echo "FAIL: GET / did not answer 200" >&2; exit 1; }
    echo "PASS: $URL is serving $VERSION"
    exit 0
  fi
  sleep 10
done

echo "FAIL: $URL/healthz did not report $VERSION within ${TIMEOUT}s; last response: $last" >&2
exit 1
