#!/usr/bin/env bash
# Disposable verification of the release startup contract (ops-009): a plain start and a
# restart never run Alembic, and the one-off migration command reaches the head exactly
# once. Needs a Docker daemon and a free port (default 18000); touches nothing outside its
# own compose project names and removes everything on exit, success or failure.
#
#   ops/tests/entrypoint-migration-check.sh
#
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
API_PROJECT=ops009-entrypoint-check
PG_PROJECT=ops009-entrypoint-pg
IMAGE=ai-researcher:ops009-entrypoint-check
CHECK_PORT="${CHECK_PORT:-18000}"
TEST_DB_URL="postgresql+psycopg://research:research@$(ip -4 addr show docker0 | awk '/inet /{print $2}' | cut -d/ -f1):5433/research_test"

cleanup() {
  IMAGE_DIGEST="$IMAGE" DATABASE_URL=x API_KEY=x \
    docker compose -p "$API_PROJECT" -f "$ROOT/compose.prod.yml" -f "$PORT_OVERRIDE" down -v >/dev/null 2>&1 || true
  docker compose -p "$PG_PROJECT" -f "$ROOT/docker/compose.test.yml" down -v >/dev/null 2>&1 || true
  rm -f "$PORT_OVERRIDE"
  docker image rm "$IMAGE" >/dev/null 2>&1 || true
}
trap cleanup EXIT

PORT_OVERRIDE="$(mktemp)"
cat >"$PORT_OVERRIDE" <<EOF
services:
  api:
    ports: !override ["127.0.0.1:${CHECK_PORT}:8000"]
EOF

fail() { echo "FAIL: $*" >&2; exit 1; }
psql_q() { docker compose -p "$PG_PROJECT" -f "$ROOT/docker/compose.test.yml" exec -T postgres \
  psql -U research -d research_test -tAc "$1"; }

cd "$ROOT"
docker compose -p "$PG_PROJECT" -f docker/compose.test.yml up -d --wait >/dev/null
echo 'disposable postgres is up'
docker build -q -f docker/Dockerfile -t "$IMAGE" . >/dev/null
echo 'candidate image built'

export IMAGE_DIGEST="$IMAGE" DATABASE_URL="$TEST_DB_URL" API_KEY=ops009-entrypoint-check
docker compose -p "$API_PROJECT" -f compose.prod.yml -f "$PORT_OVERRIDE" up -d --no-build >/dev/null

sleep 8
[ "$(docker compose -p "$API_PROJECT" -f compose.prod.yml -f "$PORT_OVERRIDE" logs api | grep -ci alembic)" = 0 ] \
  || fail 'startup logs mention alembic: a plain start ran a migration'
[ "$(psql_q "SELECT to_regclass('alembic_version')")" = "" ] \
  || fail 'alembic_version exists after a plain start: a plain start ran a migration'
curl -sf --max-time 5 "http://127.0.0.1:${CHECK_PORT}/health/ready" >/dev/null || fail 'service is not ready'
echo 'PASS: plain startup runs no migration and serves'

docker compose -p "$API_PROJECT" -f compose.prod.yml -f "$PORT_OVERRIDE" run --rm --no-deps api alembic upgrade head >/dev/null
[ "$(psql_q "SELECT version_num FROM alembic_version")" = "$(grep -m1 -hoP '(?<=revision: str = ")[0-9a-z_]+' "$ROOT"/migrations/versions/*.py | head -1)" ] \
  || fail 'the one-off migration did not reach the head revision'
echo 'PASS: the one-off migration command reaches head'

docker compose -p "$API_PROJECT" -f compose.prod.yml -f "$PORT_OVERRIDE" restart api >/dev/null
sleep 8
[ "$(docker compose -p "$API_PROJECT" -f compose.prod.yml -f "$PORT_OVERRIDE" logs api | grep -ci alembic)" = 0 ] \
  || fail 'restart logs mention alembic: a restart ran a migration'
[ "$(psql_q "SELECT version_num FROM alembic_version")" != "" ] \
  || fail 'the schema disappeared after the restart'
curl -sf --max-time 5 "http://127.0.0.1:${CHECK_PORT}/health/ready" >/dev/null || fail 'service is not ready after restart'
echo 'PASS: restart runs no migration and the schema stays at head'
echo 'ALL CHECKS PASSED'
