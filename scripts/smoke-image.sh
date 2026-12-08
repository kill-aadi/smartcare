#!/usr/bin/env bash
# Build the production image and check it the way Azure will run it: gunicorn, DEBUG off,
# static files from whitenoise, /healthz, `check --deploy`, a non-root user.
# Usage: scripts/smoke-image.sh [image-tag]     (used by CI's docker job and locally)
set -euo pipefail

cd "$(dirname "$0")/.."
TAG="${1:-smartcare-web:smoke}"
VERSION="smoke-123"
RUN_ID="smartcare-smoke-$$"
NET="$RUN_ID-net"
DB="$RUN_ID-db"
APP="$RUN_ID-app"
PORT="${SMOKE_PORT:-18000}"

cleanup() {
  docker rm -f "$APP" "$DB" >/dev/null 2>&1 || true
  docker network rm "$NET" >/dev/null 2>&1 || true
}
trap cleanup EXIT

fail() {
  echo "FAIL: $*" >&2
  docker logs --tail 50 "$APP" >&2 2>/dev/null || true
  exit 1
}

echo "==> Building $TAG (target prod)"
docker build --quiet --target prod --build-arg APP_VERSION="$VERSION" -t "$TAG" backend >/dev/null

docker network create "$NET" >/dev/null
docker run -d --name "$DB" --network "$NET" \
  -e POSTGRES_USER=smartcare -e POSTGRES_PASSWORD=smartcare -e POSTGRES_DB=smartcare \
  postgres:16-alpine >/dev/null
for _ in $(seq 1 60); do
  docker exec "$DB" pg_isready -U smartcare -d smartcare >/dev/null 2>&1 && break
  sleep 1
done

SECRET_KEY="$(openssl rand -hex 32)"
docker run -d --name "$APP" --network "$NET" -p "127.0.0.1:$PORT:8000" \
  -e DEBUG=false \
  -e SECRET_KEY="$SECRET_KEY" \
  -e DATABASE_URL="postgres://smartcare:smartcare@$DB:5432/smartcare" \
  -e ALLOWED_HOSTS=localhost \
  -e HTTPS=true \
  -e STATIC_STORAGE=manifest \
  "$TAG" >/dev/null

echo "==> Migrating"
docker exec "$APP" python manage.py migrate --noinput >/dev/null || fail "migrate"

BASE="http://localhost:$PORT"
for _ in $(seq 1 30); do
  curl -fsS "$BASE/healthz" >/dev/null 2>&1 && break
  sleep 1
done

echo "==> /healthz"
body="$(curl -fsS "$BASE/healthz")" || fail "/healthz did not answer 200"
expected="{\"status\": \"ok\", \"version\": \"$VERSION\"}"
[ "$body" = "$expected" ] || fail "/healthz body: $body (want $expected)"

echo "==> / and a static file"
# HTTPS=true trusts X-Forwarded-Proto from the ingress; send it as Azure's ingress would.
page="$(curl -fsS -H 'X-Forwarded-Proto: https' "$BASE/")" || fail "GET / did not answer 200"
css="$(printf '%s' "$page" | grep -o '/static/[^"]*\.css' | head -1)"
[ -n "$css" ] || fail "no /static/…css link on /"
curl -fsS -o /dev/null -H 'X-Forwarded-Proto: https' "$BASE$css" || fail "static file $css not served"

echo "==> check --deploy"
docker exec "$APP" python manage.py check --deploy --fail-level WARNING >/dev/null || fail "check --deploy"

echo "==> user"
uid="$(docker exec "$APP" id -u)"
[ "$uid" = "10001" ] || fail "runs as uid $uid (want 10001)"

echo "PASS: production image $TAG"
