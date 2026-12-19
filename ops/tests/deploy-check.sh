#!/usr/bin/env bash
# Disposable integration matrix for ops/deploy.sh (ops-009). It builds a production-like
# stack with nothing from the real host: a disposable PostgreSQL, a local Docker registry
# holding four healthy images plus broken ones, and a TLS proxy imitating the reverse
# proxy in front of the API. Every scenario drives ops/deploy.sh itself and asserts the
# contract: rejections change nothing, a successful release measures itself, a failed
# release never lies, and retention never touches other applications.
#
#   ops/tests/deploy-check.sh --core     short ops-009 acceptance gate
#   ops/tests/deploy-check.sh            extended matrix for ops-011
#
# Never run it on the VPS: it stops and replaces the `api` stack of DEPLOY_PROJECT.
set -uo pipefail

MODE=full
if [ ${1:-} = --core ]; then MODE=core; shift; fi
[ $# = 0 ] || { echo 'usage: deploy-check.sh [--core]' >&2; exit 2; }

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
WORK="$(mktemp -d /tmp/ops009-deploy-check.XXXXXX)"
PROJECT=ops009-deploy-check
PG_PROJECT=ops009-deploy-pg
REPO=127.0.0.1:55000/ai-researcher-py
GATEWAY="$(ip -4 addr show docker0 | awk '/inet /{print $2}' | cut -d/ -f1)"
DB_URL="postgresql+psycopg://research:research@${GATEWAY}:5433/research_test"
API_KEY=deploy-check-key
STATE="$WORK/state"
PASS=0
FAILED=0

cleanup() {
  IMAGE_DIGEST=placeholder DATABASE_URL=x API_KEY=x \
    docker compose -p "$PROJECT" -f "$ROOT/docker-compose.yml" down -v >/dev/null 2>&1 || true
  IMAGE_DIGEST=placeholder DATABASE_URL=x API_KEY=x \
    docker compose -p "$PROJECT" -f "$ROOT/compose.prod.yml" down -v >/dev/null 2>&1 || true
  docker compose -p "$PG_PROJECT" -f "$ROOT/docker/compose.test.yml" down -v >/dev/null 2>&1 || true
  docker rm -f "$PROJECT-registry" "$PROJECT-proxy" >/dev/null 2>&1 || true
  if [ "${FAILED:-0}" != 0 ]; then  # keep the deploy outputs for diagnosis
    rm -rf "/tmp/ops009-deploy-check-keep" && cp -r "$WORK" /tmp/ops009-deploy-check-keep
  fi
  rm -rf "$WORK"
}
trap cleanup EXIT

say()  { printf '\n== %s\n' "$*"; }
pass() { PASS=$((PASS + 1)); echo "PASS  $*"; }
fail() { FAILED=$((FAILED + 1)); echo "FAIL  $*"; }
eq()   { # eq description expected actual
  [ "$2" = "$3" ] && pass "$1" || fail "$1 (expected '$2', got '$3')"
}
deploy() { # deploy [-c] [VAR=val ...] -- <deploy.sh args...>; rc comes back on stdout
  local rc=0 flag=() envs=()
  while [ $# -gt 0 ] && [ "$1" != "--" ]; do
    case "$1" in
      -c) flag=(--rollback-compatible) ;;
      *) envs+=("$1") ;;
    esac
    shift
  done
  shift
  # A per-call output file: CALLS would never survive the command substitution the
  # assertions wrap every deploy in, so the file is named by the wall clock instead.
  local OUT_FILE="$WORK/deploy-$(date +%s%N).out"
  ln -sfn "$OUT_FILE" "$WORK/deploy-latest.out"
  env DEPLOY_IMAGE_REPOSITORY="$REPO" DEPLOY_PROJECT="$PROJECT" DEPLOY_STATE_DIR="$STATE" \
    DEPLOY_HEALTH_URL="http://127.0.0.1:8000/health/ready" \
    DEPLOY_HEALTH_WAIT="${DEPLOY_HEALTH_WAIT:-45}" DEPLOY_SMOKE_TIMEOUT=60 \
    DEPLOY_MIN_FREE_MB="${DEPLOY_MIN_FREE_MB:-100}" REPORT="$WORK/smoke-report.txt" \
    BASE="https://127.0.0.1" ENV_FILE=/nonexistent API_KEY="$API_KEY" \
    DATABASE_URL="$DB_URL" CURL_CA_BUNDLE="$WORK/cert.pem" \
    ${envs[@]+"${envs[@]}"} \
    bash "$ROOT/ops/deploy.sh" ${flag[@]+"${flag[@]}"} "$@" >"$OUT_FILE" 2>&1 || rc=$?
  echo "$rc"
}
running_image() { docker inspect --format '{{.Image}}' "$PROJECT-api-1" 2>/dev/null; }
running_ref()   { docker inspect --format '{{.Config.Image}}' "$PROJECT-api-1" 2>/dev/null; }
started_at()   { docker inspect --format '{{.State.StartedAt}}' "$PROJECT-api-1" 2>/dev/null; }
log_field()    { tail -1 "$STATE/deploy-log.jsonl" 2>/dev/null \
                   | python3 -c "import json,sys; print(json.loads(sys.stdin.read()).get(sys.argv[1],''))" "$1"; }
state_json()  { python3 -c "import json,sys,functools; v=functools.reduce(lambda d,k: d.get(k,{}) if isinstance(d,dict) else {}, sys.argv[2].split('.'), json.load(open(sys.argv[1]))); print(v if isinstance(v,str) else '')" \
                   "$STATE/release-state.json" "$1" 2>/dev/null; }
db_revision() { docker compose -p "$PG_PROJECT" -f "$ROOT/docker/compose.test.yml" exec -T postgres \
  psql -U research -d research_test -tAc "SELECT COALESCE((SELECT version_num FROM alembic_version),'<no table>')" 2>/dev/null; }
api_up() { # manual recovery, the way the runbook does it by hand
  case "${1:-source}" in
    source) docker compose -p "$PROJECT" -f "$ROOT/docker-compose.yml" up -d --no-build >/dev/null 2>&1 ;;
    *) IMAGE_DIGEST="$1" docker compose -p "$PROJECT" -f "$ROOT/compose.prod.yml" up -d --no-build >/dev/null 2>&1 ;;
  esac
  for _ in $(seq 1 30); do
    curl -sf --max-time 5 http://127.0.0.1:8000/health/ready >/dev/null && return 0
    sleep 1
  done
  return 1
}

# ---------------------------------------------------------------- infrastructure
mkdir -p "$STATE"
say 'disposable infrastructure'
docker compose -p "$PG_PROJECT" -f "$ROOT/docker/compose.test.yml" up -d --wait >/dev/null || { echo 'postgres failed'; exit 1; }
docker run -d --name "$PROJECT-registry" -p 127.0.0.1:55000:5000 registry:2 >/dev/null || { echo 'registry failed'; exit 1; }

openssl req -x509 -newkey rsa:2048 -nodes -days 2 \
  -keyout "$WORK/key.pem" -out "$WORK/cert.pem" \
  -subj "/O=Let's Encrypt/CN=deploy-check" -addext "subjectAltName=IP:127.0.0.1" >/dev/null 2>&1

docker build -q -f "$ROOT/docker/Dockerfile" -t ai-researcher:0.1.0 "$ROOT" >/dev/null
mkdir -p "$WORK/proxy-context"
cp "$ROOT/ops/tests/tls-proxy.py" "$WORK/proxy-context/"
printf 'FROM ai-researcher:0.1.0\nCOPY tls-proxy.py /tls-proxy.py\n' >"$WORK/proxy-context/Dockerfile"
docker build -q "$WORK/proxy-context" -t "$PROJECT-proxy" >/dev/null
docker run -d --name "$PROJECT-proxy" --network host --user 0 --entrypoint python3 \
  -v "$WORK":/certs:ro "$PROJECT-proxy" /tls-proxy.py >/dev/null

# ---------------------------------------------------------------- candidate images
say 'candidate images'
build_variant() { # build_variant name sed-expr label [extra-file-src]
  local name="$1" sedexpr="$2" label="$3" digest
  local tree="$WORK/tree-$name"
  mkdir -p "$tree"
  tar -C "$ROOT" --exclude=.venv --exclude=.git --exclude=__pycache__ --exclude=.deploy \
      --exclude=.pytest_cache --exclude=.ruff_cache -cf - . | tar -C "$tree" -xf -
  [ -n "$sedexpr" ] && find "$tree/docker/Dockerfile" "$tree/app" -type f -exec sed -i "$sedexpr" {} +
  docker build -q -f "$tree/docker/Dockerfile" --label "deploy-check.variant=$label" -t "dc:$name" "$tree" >/dev/null
  docker tag "dc:$name" "$REPO:$name"
  docker push "$REPO:$name" >/dev/null
  digest="$REPO@$(docker image inspect --format '{{index .RepoDigests 0}}' "$REPO:$name" | cut -d@ -f2)"
  docker rmi "dc:$name" "$REPO:$name" >/dev/null   # so the first release is a real download
  echo "$digest"
}
DIGEST_A="$(build_variant a '' a)"
DIGEST_B="$(build_variant b '' b)"
DIGEST_BROKEN="$(build_variant broken 's/"--port", "8000"/"--port", "9999"/' broken)"

if [ "$MODE" = core ]; then
  mkdir -p "$WORK/tree-migfail/migrations/versions"
  tar -C "$ROOT" --exclude=.venv --exclude=.git --exclude=__pycache__ --exclude=.deploy \
    --exclude=.pytest_cache --exclude=.ruff_cache -cf - . | tar -C "$WORK/tree-migfail" -xf -
  cat >"$WORK/tree-migfail/migrations/versions/9998_fail_probe.py" <<'EOF'
"""A disposable failing migration probe; never merged into the application."""

revision: str = "9998_fail_probe"
down_revision: str | None = "20261210_0001"


def upgrade() -> None:
    raise RuntimeError("disposable migration failure probe")


def downgrade() -> None:
    pass
EOF
  docker build -q -f "$WORK/tree-migfail/docker/Dockerfile" \
    --label "deploy-check.variant=migfail" -t dc:migfail "$WORK/tree-migfail" >/dev/null
  docker tag dc:migfail "$REPO:migfail"
  docker push "$REPO:migfail" >/dev/null
  DIGEST_MIGFAIL="$REPO@$(docker image inspect --format '{{index .RepoDigests 0}}' "$REPO:migfail" | cut -d@ -f2)"
  docker rmi dc:migfail "$REPO:migfail" >/dev/null
else
  DIGEST_C="$(build_variant c '' c)"
  DIGEST_D="$(build_variant d '' d)"
  DIGEST_SMOKEBROKEN="$(build_variant smokebroken 's/return HealthStatus(status="ok")/return HealthStatus(status="broken")/' smokebroken)"

  mkdir -p "$WORK/tree-fake/migrations/versions"
  tar -C "$ROOT" --exclude=.venv --exclude=.git --exclude=__pycache__ --exclude=.deploy \
      --exclude=.pytest_cache --exclude=.ruff_cache -cf - . | tar -C "$WORK/tree-fake" -xf -
  cat >"$WORK/tree-fake/migrations/versions/9999_fake_probe.py" <<'EOF'
"""A disposable probe migration of the deploy-check harness (never merged)."""

revision: str = "9999_fake_probe"
down_revision: str | None = "20261210_0001"

from alembic import op
import sqlalchemy as sa


def upgrade() -> None:
    op.create_table("fake_probe", sa.Column("id", sa.Integer, primary_key=True))


def downgrade() -> None:
    op.drop_table("fake_probe")
EOF
  sed -i 's/"--port", "8000"/"--port", "9999"/' "$WORK/tree-fake/docker/Dockerfile"
  docker build -q -f "$WORK/tree-fake/docker/Dockerfile" --label "deploy-check.variant=fakebroken" \
    -t dc:fakebroken "$WORK/tree-fake" >/dev/null
  docker tag dc:fakebroken "$REPO:fakebroken"
  docker push "$REPO:fakebroken" >/dev/null
  DIGEST_FAKEBROKEN="$REPO@$(docker image inspect --format '{{index .RepoDigests 0}}' "$REPO:fakebroken" | cut -d@ -f2)"
  docker rmi dc:fakebroken "$REPO:fakebroken" >/dev/null
fi

# ---------------------------------------------------------------- the "existing production"
export DATABASE_URL="$DB_URL" API_KEY="$API_KEY"
docker compose -p "$PROJECT" -f "$ROOT/docker-compose.yml" run --rm --no-deps -T api alembic upgrade head >/dev/null
docker compose -p "$PROJECT" -f "$ROOT/docker-compose.yml" up -d --no-build >/dev/null
api_up source
SOURCE_ID="$(running_image)"
SOURCE_STARTED="$(started_at)"

# ---------------------------------------------------------------- short core gate
if [ "$MODE" = core ]; then
  say 'core: successful same-schema release'
  eq 'the first digest release succeeds' 0 "$(deploy -- "$DIGEST_A")"
  eq 'the service runs the selected digest' "$DIGEST_A" "$(running_ref)"
  eq 'migration is skipped at head' 'already-at-head' "$(log_field migration_result)"
  eq 'the release reports success' 'success' "$(log_field result)"

  say 'core: migration failure leaves the old service running'
  BEFORE_ID="$(running_image)"
  BEFORE_REV="$(db_revision)"
  eq 'the failing migration rejects the release' 1 "$(deploy -c -- "$DIGEST_MIGFAIL")"
  eq 'the old image is still serving' "$BEFORE_ID" "$(running_image)"
  eq 'the database revision is unchanged' "$BEFORE_REV" "$(db_revision)"
  eq 'the failed attempt is recorded' 'failed' "$(log_field result)"

  say 'core: readiness failure restores the compatible image'
  eq 'the broken candidate fails' 1 "$(DEPLOY_HEALTH_WAIT=15 deploy -- "$DIGEST_BROKEN")"
  eq 'the prior image is restored' "$DIGEST_A" "$(running_ref)"
  eq 'the rollback is recorded' 'restored' "$(log_field rollback)"
  eq 'the attempted release remains failed' 'failed' "$(log_field result)"

  say 'core: retention preserves rollback and unrelated images'
  eq 'the next healthy release succeeds' 0 "$(deploy -- "$DIGEST_B")"
  eq 'the current digest is B' "$DIGEST_B" "$(state_json current.ref)"
  eq 'the previous digest is A' "$DIGEST_A" "$(state_json previous.ref)"
  docker image inspect "$DIGEST_B" >/dev/null 2>&1 && pass 'current image is retained' || fail 'current image is retained'
  docker image inspect "$DIGEST_A" >/dev/null 2>&1 && pass 'previous image is retained' || fail 'previous image is retained'
  docker image inspect postgres:17-alpine >/dev/null 2>&1 && pass 'unrelated postgres image is retained' || fail 'unrelated postgres image is retained'
  docker image inspect registry:2 >/dev/null 2>&1 && pass 'unrelated registry image is retained' || fail 'unrelated registry image is retained'
  [ -z "$(docker image inspect --format '{{.Id}}' "$DIGEST_BROKEN" 2>/dev/null)" ] \
    && pass 'unused project candidate was removed' || fail 'unused project candidate was removed'

  say "SUMMARY: passed=$PASS failed=$FAILED"
  [ "$FAILED" = 0 ]
  exit $?
fi

# ---------------------------------------------------------------- 3.1 rejections change nothing
say '3.1 unsafe selections are refused before anything happens'
eq 'a tag is refused' 1 "$(deploy -- "$REPO:latest")"
eq 'a foreign repository is refused' 1 "$(deploy -- "ghcr.io/someone/else@$(cut -d@ -f2 <<<"$DIGEST_A")")"
eq 'a malformed digest is refused' 1 "$(deploy -- "$REPO@sha256:$(printf 'a%.0s' $(seq 1 63))")"
eq 'a missing selection is refused' 1 "$(deploy)"
eq 'insufficient disk is refused' 1 "$(deploy DEPLOY_MIN_FREE_MB=999999 -- "$DIGEST_A")"
# Hold the lock on the harness's own descriptor: flock with a command forks a child that
# survives a kill and keeps the inherited lock open, so no background holder is used.
exec 9>"$STATE/lock"
flock -n 9 || true
eq 'a concurrent release is refused' 1 "$(deploy -- "$DIGEST_A")"
exec 9>&-
eq 'the source-built service survived the rejections' "$SOURCE_ID" "$(running_image)"
eq 'the source-built service was not restarted' "$SOURCE_STARTED" "$(started_at)"
eq 'no release state was created by the rejections' '' "$(state_json current.ref)"

# ---------------------------------------------------------------- 3.3 the measured first digest release
say '3.3 the first digest release over the source-built stack'
eq 'the release succeeds' 0 "$(deploy -- "$DIGEST_A")"
eq 'the pull was a real download' 'downloaded' "$(log_field pull_result)"
eq 'the deploy log reports success' 'success' "$(log_field result)"
eq 'the service runs the digest image' "$DIGEST_A" "$(running_ref)"
python3 - "$STATE/release-state.json" <<'PY' && pass 'the state kept the source-built identity for rollback' \
  || fail 'the state kept the source-built identity for rollback'
import json, sys
state = json.load(open(sys.argv[1]))
assert state["previous"]["ref"] == "ai-researcher:0.1.0", state["previous"]
assert state["current"]["ref"].startswith("127.0.0.1:55000/ai-researcher-py@sha256:"), state["current"]
PY
BEFORE_ID="$(running_image)"

# ---------------------------------------------------------------- 3.2 idempotent retry
say '3.2 an idempotent retry does not restart the service'
eq 'the retry succeeds' 0 "$(deploy -- "$DIGEST_A")"
eq 'the retry reports already-current' 'already-current' "$(log_field result)"
eq 'the retry did not touch the container' "$BEFORE_ID" "$(running_image)"

# ---------------------------------------------------------------- chained releases
say 'chained releases move current and previous'
eq 'release B succeeds' 0 "$(deploy -- "$DIGEST_B")"
eq 'release C succeeds' 0 "$(deploy -- "$DIGEST_C")"
eq 'release D succeeds' 0 "$(deploy -- "$DIGEST_D")"
eq 'current is D' "$DIGEST_D" "$(state_json current.ref)"
eq 'previous is C' "$DIGEST_C" "$(state_json previous.ref)"
eq 'redeploying the retained C reports a cached pull' 'cached' \
  "$(deploy -- "$DIGEST_C" >/dev/null; log_field pull_result)"
eq 'redeploying D restores the chain' "$DIGEST_D" "$(deploy -- "$DIGEST_D" >/dev/null; state_json current.ref)"

# ---------------------------------------------------------------- 3.2 interruption handling
say '3.2 interruption: resume at verification, refuse a mismatch'
D_STARTED="$(started_at)"
python3 - "$STATE/release-state.json" "$DIGEST_D" <<'PY'
import json, sys
state = json.load(open(sys.argv[1]))
state["in_progress"] = {"target": sys.argv[2], "stage": "verification", "started_utc": "simulated"}
json.dump(state, open(sys.argv[1], "w"), indent=1)
PY
eq 'the interrupted release resumes and completes' 0 "$(deploy)"
eq 'the resume did not restart the service' "$D_STARTED" "$(started_at)"
eq 'the resume finalized the state' "$DIGEST_D" "$(state_json current.ref)"
eq 'the resume cleared in_progress' '' "$(state_json in_progress.target)"

python3 - "$STATE/release-state.json" <<'PY'
import json, sys
state = json.load(open(sys.argv[1]))
state["current"]["image_id"] = "sha256:" + "0" * 64
json.dump(state, open(sys.argv[1], "w"), indent=1)
PY
eq 'a state mismatch stops for manual inspection' 1 "$(deploy -- "$DIGEST_A")"
python3 - "$STATE/release-state.json" "$(running_image)" <<'PY'
import json, sys
state = json.load(open(sys.argv[1]))
state["current"]["image_id"] = sys.argv[2]
json.dump(state, open(sys.argv[1], "w"), indent=1)
PY

# ---------------------------------------------------------------- 3.3 a failed pull leaves the service alone
say '3.3 a failed pull changes nothing'
eq 'an unpullable digest fails' 1 "$(deploy -- "$REPO@sha256:$(printf 'e%.0s' $(seq 1 64))")"
eq 'the running release survived the failed pull' "$DIGEST_D" "$(running_ref)"
eq 'the failed pull cleared in_progress' '' "$(state_json in_progress.target)"

# ---------------------------------------------------------------- 4.1/4.2 failure paths
# DEPLOY_HEALTH_WAIT also bounds verification after rollback. Give the healthy
# rollback image enough time to pass its Docker health check on a cold host.
say '4.1 a readiness timeout fails the release; 4.2 rollback restores and keeps the failure'
eq 'the broken release fails' 1 "$(DEPLOY_HEALTH_WAIT=15 deploy -- "$DIGEST_BROKEN")"
eq 'the previous release was restored' "$DIGEST_D" "$(running_ref)"
eq 'the rollback is recorded' 'restored' "$(log_field rollback)"
eq 'the failure stands in the log' 'failed' "$(log_field result)"

say '4.1 an external smoke failure fails the release; 4.2 rollback restores'
eq 'the smoke-broken release fails' 1 "$(deploy -- "$DIGEST_SMOKEBROKEN")"
eq 'the smoke-broken image was rolled back' "$DIGEST_D" "$(running_ref)"
eq 'the smoke-failure rollback is recorded' 'restored' "$(log_field rollback)"

say '4.2 no previous release: a bare host records manual recovery'
IMAGE_DIGEST=placeholder docker compose -p "$PROJECT" -f "$ROOT/compose.prod.yml" down >/dev/null 2>&1
rm -rf "$STATE"
eq 'a first release with a broken image fails' 1 "$(DEPLOY_HEALTH_WAIT=3 deploy -- "$DIGEST_BROKEN")"
eq 'manual recovery is recorded' 'no-previous-release' "$(log_field rollback)"
api_up "$DIGEST_D"

say '4.2 a rollback failure is recorded explicitly'
python3 - "$STATE/release-state.json" "$(running_image)" <<'PY'
import json, sys
path, image_id = sys.argv[1], sys.argv[2]
state = json.load(open(path))
state["current"] = {"kind": "digest", "ref": "127.0.0.1:55000/ai-researcher-py@sha256:" + "f" * 64, "image_id": image_id}
json.dump(state, open(path, "w"), indent=1)
PY
eq 'the release with an unrestorable current fails' 1 "$(DEPLOY_HEALTH_WAIT=3 deploy -- "$DIGEST_BROKEN")"
eq 'the rollback failure is recorded' 'failed' "$(log_field rollback)"
python3 - "$STATE/release-state.json" "$DIGEST_D" <<'PY'
import json, sys
state = json.load(open(sys.argv[1]))
state["current"]["ref"] = sys.argv[2]
json.dump(state, open(sys.argv[1], "w"), indent=1)
PY
api_up "$DIGEST_D"

# ---------------------------------------------------------------- migration compatibility gate
say 'the schema-change gate: refuse without proof, proceed with it'
eq 'a schema change without the proof flag is refused' 1 "$(deploy -- "$DIGEST_FAKEBROKEN")"
eq 'the refusal left the database alone' '20261210_0001' "$(db_revision)"
eq 'the refusal left the service alone' "$DIGEST_D" "$(running_ref)"
eq 'a schema change with the proof flag proceeds and fails at readiness' \
  1 "$(DEPLOY_HEALTH_WAIT=15 deploy -c -- "$DIGEST_FAKEBROKEN")"
eq 'the compatible rollback restored the service' "$DIGEST_D" "$(running_ref)"
eq 'the compatible rollback is recorded' 'restored' "$(log_field rollback)"
eq 'the database was not downgraded by the rollback' '9999_fake_probe' "$(db_revision)"

# Manual database recovery of the disposable cluster (the runbook's documented step):
# the probe migration is rolled back by hand so the final release is a normal one.
docker compose -p "$PG_PROJECT" -f "$ROOT/docker/compose.test.yml" exec -T postgres \
  psql -U research -d research_test -c 'DROP TABLE IF EXISTS fake_probe; UPDATE alembic_version SET version_num='"'"'20261210_0001'"'"';' >/dev/null

# ---------------------------------------------------------------- 4.3 retention
say '4.3 retention keeps current and previous, removes only project images'
eq 'the final healthy release succeeds' 0 "$(deploy -- "$DIGEST_B")"
eq 'current is B' "$DIGEST_B" "$(state_json current.ref)"
eq 'previous is D' "$DIGEST_D" "$(state_json previous.ref)"
[ -z "$(docker image inspect --format '{{.Id}}' "$DIGEST_A" 2>/dev/null)" ] \
  && pass 'the unused image A is gone' || fail 'the unused image A is gone'
[ -z "$(docker image inspect --format '{{.Id}}' "$DIGEST_C" 2>/dev/null)" ] \
  && pass 'the unused image C is gone' || fail 'the unused image C is gone'
[ -z "$(docker image inspect --format '{{.Id}}' "$DIGEST_BROKEN" 2>/dev/null)" ] \
  && pass 'the broken candidate is gone' || fail 'the broken candidate is gone'
docker image inspect "$DIGEST_B" >/dev/null 2>&1 && pass 'the current image is retained' || fail 'the current image is retained'
docker image inspect "$DIGEST_D" >/dev/null 2>&1 && pass 'the previous image is retained' || fail 'the previous image is retained'
docker image inspect ai-researcher:0.1.0 >/dev/null 2>&1 \
  && pass 'the source-built emergency image is retained' || fail 'the source-built emergency image is retained'
docker image inspect postgres:17-alpine >/dev/null 2>&1 \
  && pass 'unrelated images are untouched' || fail 'unrelated images are untouched'
docker image inspect registry:2 >/dev/null 2>&1 \
  && pass 'the registry image is untouched' || fail 'the registry image is untouched'

say "SUMMARY: passed=$PASS failed=$FAILED"
[ "$FAILED" = 0 ]
