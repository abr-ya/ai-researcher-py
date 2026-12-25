#!/usr/bin/env bash
# Disposable Nginx check of the demo hosting and gateway contract.
#
#   ops/tests/nginx-demo-check.sh
#
# Starts a temporary nginx:alpine container with the tracked site file, a temporary
# self-signed certificate, a fake current demo version and a stub host-only key snippet.
# A stub server inside the same container stands in for the API on 127.0.0.1:8000 and
# echoes the received X-API-Key header so the override is observable. No real secret is
# read or printed, and the script never runs `nginx -T`.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
IMAGE="${NGINX_CHECK_IMAGE:-nginx:alpine}"
NAME="ai-researcher-nginx-demo-check-$$"
WORK="$(mktemp -d /tmp/nginx-demo-check.XXXXXX)"
PASS=0
FAIL=0
FAKE_KEY="stub-upstream-key-not-real"
CLIENT_KEY="client-supplied-key-must-not-pass"
DOMAIN="31.187.73.201.sslip.io"

cleanup() {
  docker rm -f "$NAME" >/dev/null 2>&1 || true
  rm -rf "$WORK"
}
trap cleanup EXIT

pass() { PASS=$((PASS + 1)); echo "PASS  $*"; }
fail() { FAIL=$((FAIL + 1)); echo "FAIL  $*"; }
check() { # description expected actual
  if [ "$2" = "$3" ]; then pass "$1"; else fail "$1 (expected '$2', got '$3')"; fi
}
contains() { # description needle haystack
  case "$3" in
    *"$2"*) pass "$1" ;;
    *) fail "$1 (missing '$2')" ;;
  esac
}
not_contains() { # description needle haystack
  case "$3" in
    *"$2"*) fail "$1 (unexpected '$2')" ;;
    *) pass "$1" ;;
  esac
}

mkdir -p "$WORK/live/versions/testsha/assets" "$WORK/certs" "$WORK/snippet"
printf '<!doctype html><title>demo-login</title>\n' > "$WORK/live/versions/testsha/index.html"
printf 'console.log("demo-asset");\n' > "$WORK/live/versions/testsha/assets/app.js"
printf '{"source_sha": "testsha", "published_at": "2026-12-25T00:00:00Z"}\n' \
  > "$WORK/live/versions/testsha/manifest.json"
ln -s versions/testsha "$WORK/live/current"
printf 'proxy_set_header X-API-Key "%s";\n' "$FAKE_KEY" \
  > "$WORK/snippet/ai-researcher-demo-key.conf"
cat > "$WORK/backend.conf" <<'EOF'
server {
    listen 127.0.0.1:8000;
    server_name _;
    location / {
        default_type text/plain;
        return 200 "$request_method $request_uri|$http_x_api_key|$http_cookie\n";
    }
}
EOF
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj "/CN=$DOMAIN" \
  -keyout "$WORK/certs/privkey.pem" -out "$WORK/certs/fullchain.pem" >/dev/null 2>&1

read -r HTTP_PORT HTTPS_PORT < <(python3 - <<'PY'
import socket

sockets = []
ports = []
for _ in range(2):
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    ports.append(sock.getsockname()[1])
    sockets.append(sock)
for sock in sockets:
    sock.close()
print(*ports)
PY
)

BASE_HTTPS="https://$DOMAIN:$HTTPS_PORT"
RESOLVE="$DOMAIN:$HTTPS_PORT:127.0.0.1"
request() { # request METHOD PATH [curl args...]
  local method="$1" path="$2"
  shift 2
  curl -sk --resolve "$RESOLVE" -X "$method" -D "$WORK/headers" -o "$WORK/body" \
    -w '%{http_code}' "$@" "$BASE_HTTPS$path"
}
header_value() { # header_value name
  tr -d '\r' < "$WORK/headers" | awk -v name="$1" 'tolower($1) == tolower(name ":") { $1=""; sub(/^ /, ""); print; exit }'
}

docker run -d --name "$NAME" \
  -p "127.0.0.1:${HTTP_PORT}:80" \
  -p "127.0.0.1:${HTTPS_PORT}:443" \
  -v "$ROOT/ops/nginx/ai-researcher.conf:/etc/nginx/conf.d/ai-researcher.conf:ro" \
  -v "$WORK/backend.conf:/etc/nginx/conf.d/zz-demo-check-backend.conf:ro" \
  -v "$WORK/certs/fullchain.pem:/etc/letsencrypt/live/$DOMAIN/fullchain.pem:ro" \
  -v "$WORK/certs/privkey.pem:/etc/letsencrypt/live/$DOMAIN/privkey.pem:ro" \
  -v "$WORK/snippet/ai-researcher-demo-key.conf:/etc/nginx/snippets/ai-researcher-demo-key.conf:ro" \
  -v "$WORK/live:/opt/ai-researcher-demo:ro" \
  "$IMAGE" >/dev/null

ready=0
for _ in $(seq 1 50); do
  if curl -sk --resolve "$RESOLVE" --max-time 1 "$BASE_HTTPS/demo/login/" >/dev/null 2>&1; then
    ready=1
    break
  fi
  sleep 0.2
done
if [ "$ready" != 1 ]; then
  echo "FAIL  nginx container did not become ready" >&2
  docker logs "$NAME" >&2 || true
  exit 1
fi

if docker exec "$NAME" nginx -t >/dev/null 2>&1; then
  pass "nginx -t accepts the tracked config with the stub snippet"
else
  fail "nginx -t accepts the tracked config with the stub snippet"
fi

status=$(request GET /demo/)
check "protected page without cookie redirects" 302 "$status"
check "protected redirect target" /demo/login/ "$(header_value location)"

status=$(request GET /demo/index.html)
check "protected index.html without cookie redirects" 302 "$status"
check "protected index.html redirect target" /demo/login/ "$(header_value location)"

status=$(request GET /demo/login/)
check "login page is public" 200 "$status"
contains "login page serves the SPA index" "demo-login" "$(cat "$WORK/body")"

status=$(request GET /demo/assets/app.js)
check "assets are public" 200 "$status"
contains "asset file is served" "demo-asset" "$(cat "$WORK/body")"

status=$(request GET /demo/ -H "Cookie: demo_session=presence-only")
check "protected page with a cookie is served" 200 "$status"
contains "cookie-gated page is the SPA index" "demo-login" "$(cat "$WORK/body")"

status=$(request GET /demo/index.html -H "Cookie: demo_session=presence-only")
check "protected index.html with a cookie is served" 200 "$status"

status=$(request GET /demo/unknown)
check "unknown /demo/ paths are refused" 404 "$status"

status=$(request GET /demo/manifest.json)
check "the published manifest is public" 200 "$status"
contains "the manifest names the current version" "testsha" "$(cat "$WORK/body")"
contains "the manifest is never cached" "no-store" "$(header_value cache-control)"

status=$(request GET /api/demo/v1/session \
  -H "X-API-Key: $CLIENT_KEY" -H "Cookie: demo_session=tester-token")
check "demo gateway forwards the session route" 200 "$status"
body="$(cat "$WORK/body")"
contains "gateway forwards method, path and cookie" \
  "GET /api/demo/v1/session|" "$body"
contains "gateway overwrites the client-sent key" "$FAKE_KEY" "$body"
not_contains "client-sent key never reaches the upstream" "$CLIENT_KEY" "$body"
contains "session cookie reaches the upstream" "demo_session=tester-token" "$body"

status=$(request GET /api/demo/v1/session)
check "demo gateway injects the key without a client header" 200 "$status"
contains "injected key reaches the upstream" "$FAKE_KEY" "$(cat "$WORK/body")"

status=$(curl -s -o /dev/null -w '%{http_code}' -H "Host: $DOMAIN" "http://127.0.0.1:$HTTP_PORT/demo/")
check "plain HTTP redirects to HTTPS" 301 "$status"

if docker run --rm \
  -v "$ROOT/ops/nginx/ai-researcher.conf:/etc/nginx/conf.d/ai-researcher.conf:ro" \
  -v "$WORK/certs/fullchain.pem:/etc/letsencrypt/live/$DOMAIN/fullchain.pem:ro" \
  -v "$WORK/certs/privkey.pem:/etc/letsencrypt/live/$DOMAIN/privkey.pem:ro" \
  "$IMAGE" nginx -t >/dev/null 2>&1; then
  fail "nginx -t refuses a missing key snippet"
else
  pass "nginx -t refuses a missing key snippet"
fi

echo "nginx-demo-check: $PASS passed, $FAIL failed"
[ "$FAIL" = 0 ]
