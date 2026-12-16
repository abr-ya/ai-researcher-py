#!/usr/bin/env bash
# Smoke test of a deployed AI Researcher API.
#
#   BASE=https://31.187.73.201.sslip.io ENV_FILE=/opt/ai-researcher/.env ./smoke-test.sh
#   ./smoke-test.sh --release     only the release gate: the API, TLS and container health
#   ./smoke-test.sh --full        also kills the container and runs the renewal dry run
#
# Every check prints PASS or FAIL, a report is written next to the script, and the exit
# code is 1 when anything failed. The API key is read from ENV_FILE (or API_KEY) and is
# never printed: the log checks count occurrences instead of showing them. `--release`
# is the release path's bounded gate (ops/deploy.sh): it verifies what a new image must
# prove — the public API over HTTPS, the redirect, the certificate and the container —
# and leaves the maintenance checks (deployed commit, proxy log, certbot timer, disk)
# to the ordinary runbook invocation.
set -uo pipefail

BASE="${BASE:-https://31.187.73.201.sslip.io}"
ENV_FILE="${ENV_FILE:-/opt/ai-researcher/.env}"
CONTAINER="${CONTAINER:-ai-researcher-api-1}"
REPO="${REPO:-/opt/ai-researcher}"
FULL=0
RELEASE=0
case "${1:-}" in
  --full) FULL=1 ;;
  --release) RELEASE=1 ;;
esac

HOSTNAME_=$(printf '%s' "$BASE" | sed -e 's#^https\?://##' -e 's#/.*##')
REPORT="${REPORT:-$(dirname "$0")/smoke-report-$(date +%Y%m%d-%H%M%S).txt}"
BODY=$(mktemp)
trap 'rm -f "$BODY"' EXIT

PASS=0
FAIL=0

say() { printf '%s\n' "$*" | tee -a "$REPORT"; }
# Results are printed as they happen, so a slow check (a container restart, a certificate
# renewal) does not look like a hang.
ok() { PASS=$((PASS + 1)); say "PASS  $1${2:+ — $2}"; }
bad() { FAIL=$((FAIL + 1)); say "FAIL  $1${2:+ — $2}"; }

request() { # request METHOD URL [curl args...] -> prints the status code, keeps the body
  local method="$1" url="$2"
  shift 2
  curl -sS --connect-timeout 5 --max-time 30 -o "$BODY" -w '%{http_code}' -X "$method" "$url" "$@" 2>/dev/null || echo 000
}

KEY="${API_KEY:-}"
if [ -z "$KEY" ] && [ -r "$ENV_FILE" ]; then
  KEY=$(grep -E '^API_KEY=' "$ENV_FILE" | head -1 | cut -d= -f2-)
fi

say "Smoke test $(date -u '+%Y-%m-%dT%H:%M:%SZ')"
say "base=$BASE host=$HOSTNAME_ repo=$REPO full=$FULL"
say ""
[ -n "$KEY" ] || say "WARN: no API key in ENV_FILE=$ENV_FILE — authenticated checks will fail"

status=$(request GET "$BASE/health")
if [ "$status" = 200 ] && grep -q '"status":"ok"' "$BODY"; then
  ok "liveness" "$status"
else
  bad "liveness" "$status $(head -c 120 "$BODY")"
fi

status=$(request GET "$BASE/health/ready")
if [ "$status" = 200 ] && grep -q '"database":"connected"' "$BODY"; then
  ok "readiness" "$status"
else
  bad "readiness" "$status $(head -c 120 "$BODY")"
fi

status=$(request GET "$BASE/api/v1/research")
if [ "$status" = 401 ]; then
  ok "request without a key is rejected" "$status"
else
  bad "request without a key is rejected" "$status"
fi

status=$(request GET "$BASE/api/v1/research?limit=5&offset=0" -H "X-API-Key: $KEY")
if [ "$status" = 200 ] && grep -q '"items"' "$BODY"; then
  ok "list with the key" "$status"
else
  bad "list with the key" "$status $(head -c 120 "$BODY")"
fi

status=$(request POST "$BASE/api/v1/research" \
  -H 'Content-Type: application/json' -H "X-API-Key: $KEY" \
  -d '{"title":"Smoke test","task":"Created by the release smoke test"}')
record_id=$(python3 -c 'import json,sys
try:
    print(json.load(sys.stdin).get("id", ""))
except Exception:
    print("")' <"$BODY" 2>/dev/null)
if [ "$status" = 201 ] && [ -n "$record_id" ]; then
  ok "create" "$status id=${record_id:0:8}…"
else
  bad "create" "$status $(head -c 160 "$BODY")"
fi

if [ -n "$record_id" ]; then
  status=$(request GET "$BASE/api/v1/research/$record_id" -H "X-API-Key: $KEY")
  [ "$status" = 200 ] && ok "read the created record" "$status" || bad "read the created record" "$status"

  status=$(request DELETE "$BASE/api/v1/research/$record_id" -H "X-API-Key: $KEY")
  [ "$status" = 204 ] && ok "delete the created record" "$status" || bad "delete the created record" "$status"

  status=$(request GET "$BASE/api/v1/research/$record_id" -H "X-API-Key: $KEY")
  [ "$status" = 404 ] && ok "the deleted record is gone" "$status" || bad "the deleted record is gone" "$status"
fi

status=$(curl -sS --connect-timeout 5 --max-time 10 -o /dev/null -w '%{http_code}' "http://$HOSTNAME_/health" 2>/dev/null || echo 000)
[ "$status" = 301 ] && ok "plain HTTP redirects" "$status" || bad "plain HTTP redirects" "$status"

if command -v openssl >/dev/null 2>&1; then
  certificate=$(echo | timeout 20 openssl s_client -connect "$HOSTNAME_:443" -servername "$HOSTNAME_" 2>/dev/null \
    | openssl x509 -noout -issuer -subject -dates 2>/dev/null | tr '\n' ' ')
  if printf '%s' "$certificate" | grep -qi 'let.s encrypt'; then
    ok "certificate" "$certificate"
  else
    bad "certificate" "$certificate"
  fi
else
  say "SKIP  certificate (openssl is not installed)"
fi

if [ "$RELEASE" = 1 ] && [ -n "$KEY" ]; then
  # The release gate never needs sudo: the proxy-log check stays with the runbook run.
  if docker logs "$CONTAINER" 2>&1 | grep -q -- "$KEY"; then
    bad "no key in the container log" "the key appears in docker logs"
  else
    ok "no key in the container log"
  fi
fi

if [ "$RELEASE" = 0 ] && [ -d "$REPO/.git" ]; then
  deployed=$(git -C "$REPO" rev-parse HEAD 2>/dev/null)
  origin=$(git -C "$REPO" rev-parse origin/master 2>/dev/null)
  if [ -n "$deployed" ] && [ "$deployed" = "$origin" ]; then
    ok "the deployed commit is origin/master" "${deployed:0:8}"
  else
    bad "the deployed commit is origin/master" "HEAD=${deployed:0:8} origin/master=${origin:0:8}"
  fi
fi

if [ "$RELEASE" = 0 ] && [ -n "$KEY" ]; then
  if sudo -n true 2>/dev/null; then
    if sudo -n grep -q -- "$KEY" /var/log/nginx/access.log 2>/dev/null; then
      bad "no key in the proxy log" "the key appears in access.log"
    else
      ok "no key in the proxy log"
    fi
  else
    say "SKIP  no key in the proxy log (sudo needs a password)"
  fi
fi

if command -v docker >/dev/null 2>&1; then
  health=$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' "$CONTAINER" 2>/dev/null)
  [ "$health" = healthy ] && ok "container is healthy" || bad "container is healthy" "${health:-unknown}"
fi

if [ "$RELEASE" = 0 ]; then
  if systemctl is-enabled --quiet certbot.timer 2>/dev/null && systemctl is-active --quiet certbot.timer 2>/dev/null; then
    ok "certbot timer is scheduled" "$(systemctl list-timers certbot.timer --no-pager 2>/dev/null | sed -n 2p | tr -s ' ')"
  else
    bad "certbot timer is scheduled" "certbot.timer is not enabled and active"
  fi
fi

if [ "$FULL" = 1 ]; then
  # A crash, not a manual stop: `docker kill` marks the container as stopped by hand, so the
  # restart policy would not fire. Asking the server process inside the container to terminate
  # is what a crash looks like from Compose's point of view.
  docker exec "$CONTAINER" kill -TERM 1 >/dev/null 2>&1

  # The entrypoint runs Alembic before uvicorn, so the container needs up to a minute and a
  # half on a cold database; poll instead of guessing, and show that the wait is progressing.
  say "… waiting for the container to come back after the crash"
  health=unknown
  for attempt in $(seq 1 30); do
    sleep 3
    health=$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' "$CONTAINER" 2>/dev/null)
    [ "$health" = healthy ] && break
    printf '    %ss: %s\n' "$((attempt * 3))" "$health"
  done
  status=$(request GET "$BASE/health")
  if [ "$status" = 200 ] && [ "$health" = healthy ]; then
    ok "the container came back after a crash" "healthy, $status"
  else
    bad "the container came back after a crash" "health=$health, $status"
  fi

  if sudo -n true 2>/dev/null; then
    say "… running the certificate renewal dry run (usually a few seconds)"
    if timeout 180 sudo -n certbot renew --dry-run >/dev/null 2>&1; then
      ok "certificate renewal dry run"
    else
      bad "certificate renewal dry run" "run sudo certbot renew --dry-run by hand"
    fi
  else
    say "SKIP  certificate renewal dry run (sudo needs a password)"
  fi
fi

say ""
say "Disk:"
df -h / | tee -a "$REPORT"
say ""
say "SUMMARY: passed=$PASS failed=$FAIL report=$REPORT"
[ "$FAIL" -eq 0 ]
