#!/usr/bin/env bash
# The guarded manual production release (ops-009). It deploys an approved, immutable
# GHCR image digest — never a mutable tag, never another repository, never a build —
# onto the running `ai-researcher` compose stack:
#
#   ops/deploy.sh [--rollback-compatible] ghcr.io/abr-ya/ai-researcher-py@sha256:<64 hex>
#
# Stages, each recorded atomically in the state file and appended to the deploy log:
#   validate -> lock -> disk preflight -> reconcile state -> idempotency -> pull
#   (measured) -> migration (controlled, once) -> compose up --no-build -> bounded
#   readiness -> bounded release smoke -> finalize | conditional rollback | failure.
#
# A failed release exits non-zero even when its rollback succeeds: a successful
# rollback never hides a failed release. The previous image is restored only when the
# schema compatibility of that image was established before the migration: identical
# Alembic revisions, or an explicit --rollback-compatible after proving on the dev
# database that the previous image serves with the new schema. Without that proof the
# release stops for manual recovery; the database is never downgraded automatically.
#
# Environment (production values are the defaults; the disposable checks override them):
#   DEPLOY_IMAGE_REPOSITORY  image repository the digest must belong to
#   DEPLOY_PROJECT           compose project name of the running stack
#   DEPLOY_STATE_DIR         release state, lock and deploy log
#   DEPLOY_HEALTH_URL        loopback readiness URL waited for after `up`
#   DEPLOY_HEALTH_WAIT       readiness attempts (each up to ~6 s) after `up`
#   DEPLOY_SMOKE_TIMEOUT     overall seconds for the release smoke script
#   DEPLOY_MIN_FREE_MB       free MB the preflight demands (candidate + rollback reserve)
#   DEPLOY_LOCK_HELD=1       the caller already holds this lock on fd 9 (the automatic trigger)
#   DEPLOY_EXPECTED_SHA       require the pulled image's OCI revision label to equal this commit
#   BASE, ENV_FILE, API_KEY   passed through to the release smoke script
set -euo pipefail

REPO="${DEPLOY_IMAGE_REPOSITORY:-ghcr.io/abr-ya/ai-researcher-py}"
PROJECT="${DEPLOY_PROJECT:-ai-researcher}"
STATE_DIR="${DEPLOY_STATE_DIR:-$(cd "$(dirname "$0")/.." && pwd)/.deploy}"
HEALTH_URL="${DEPLOY_HEALTH_URL:-http://127.0.0.1:8000/health/ready}"
HEALTH_WAIT="${DEPLOY_HEALTH_WAIT:-90}"
SMOKE_TIMEOUT="${DEPLOY_SMOKE_TIMEOUT:-180}"
MIN_FREE_MB="${DEPLOY_MIN_FREE_MB:-800}"
BASE_URL="${BASE:-https://31.187.73.201.sslip.io}"
SMOKE_FINISHED_UTC=''

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STATE_FILE="$STATE_DIR/release-state.json"
LOCK_FILE="$STATE_DIR/lock"
DEPLOY_LOG="$STATE_DIR/deploy-log.jsonl"
CONTAINER="$PROJECT-api-1"

now_utc() { date -u '+%Y-%m-%dT%H:%M:%SZ'; }
now_mono() { date +%s%N; }
elapsed() { # elapsed start_ns end_ns -> seconds with one decimal
  local d=$(( ($2 - $1) / 100000000 ))
  printf '%s.%ss' "$(( d / 10 ))" "$(( d % 10 ))"
}
die() { echo "DEPLOY FAILED: $*" >&2; exit 1; }
note() { echo "deploy: $*"; }

# compose.prod.yml interpolates ${IMAGE_DIGEST:?…} into the service image, so every
# compose call needs the variable — a placeholder for inspection commands.
prod_compose() { IMAGE_DIGEST="${PROD_IMAGE_DIGEST:-unresolved}" docker compose -p "$PROJECT" -f "$ROOT/compose.prod.yml" "$@"; }

# ---------------------------------------------------------------- state (JSON, atomic)
state_get() { # state_get dotted.path -> value, or "" when absent
  python3 - "$STATE_FILE" "$1" <<'PY'
import json, os, sys
path, key = sys.argv[1], sys.argv[2]
current = json.load(open(path)) if os.path.exists(path) else {}
for part in key.split('.'):
    if isinstance(current, dict) and part in current:
        current = current[part]
    else:
        current = None
        break
if current is None or current is False:
    print('')
elif current is True:
    print('true')
else:
    print(current if isinstance(current, str) else json.dumps(current))
PY
}
state_set() { # state_set dotted.path json-value
  python3 - "$STATE_FILE" "$1" "$2" <<'PY'
import json, os, sys
path, key, value = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
data = json.load(open(path)) if os.path.exists(path) else {}
current = data
for part in key.split('.')[:-1]:
    current = current.setdefault(part, {})
current[key.split('.')[-1]] = value
tmp = path + '.tmp'
with open(tmp, 'w') as f:
    json.dump(data, f, indent=1)
    f.write('\n')
os.chmod(tmp, 0o600)
os.replace(tmp, path)
PY
}
log_release() { # log_release key=value... -> one JSON line in the deploy log and on stdout
  python3 - "$DEPLOY_LOG" "$@" <<'PY'
import json, sys
record = {}
for arg in sys.argv[2:]:  # callers pass ready key=value words, not alternating pairs
    key, _, value = arg.partition("=")
    record[key] = value
line = json.dumps(record)
with open(sys.argv[1], "a") as f:
    f.write(line + "\n")
print("HOST_RELEASE_RESULT=" + line)
PY
}
free_mb() { df -B M --output=avail . | tail -1 | tr -dc '0-9'; }

# ---------------------------------------------------------------- verification of a serving stack
wait_ready() { # wait_ready attempts -> 0 when the readiness URL answers in time
  local attempt
  for attempt in $(seq 1 "$1"); do
    if curl -sf --max-time 5 "$HEALTH_URL" >/dev/null; then return 0; fi
    sleep 1
  done
  return 1
}
wait_container_healthy() { # bounded wait for the Docker health state after a switch; the
  local attempt status   # release smoke checks it, and it lags readiness by up to a check interval
  for attempt in $(seq 1 "$1"); do
    status="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' "$CONTAINER" 2>/dev/null)"
    case "$status" in
      healthy) return 0 ;;
      none) return 0 ;;   # no healthcheck configured: the smoke's own gate reports that
    esac
    sleep 1
  done
  return 1
}
smoke_release() { # the external HTTPS release gate, bounded by DEPLOY_SMOKE_TIMEOUT
  timeout "$SMOKE_TIMEOUT" env BASE="$BASE_URL" CONTAINER="$CONTAINER" \
    API_KEY="${API_KEY:-}" ENV_FILE="${ENV_FILE:-/opt/ai-researcher/.env}" \
    "$ROOT/ops/smoke-test.sh" --release
}

# ---------------------------------------------------------------- conditional rollback
rollback_failed() {
  state_set last_failure "{\"utc\": \"$(now_utc)\", \"target\": \"$TARGET\", \"rollback\": \"failed\", \"stage\": \"${STAGE:-}\"}"
  log_release "utc=$(now_utc)" "digest=$TARGET" "result=failed" "rollback=failed"
  echo "deploy: ROLLBACK FAILED — manual recovery required; the failed release $TARGET and the failed rollback are both recorded" >&2
  exit 1
}
fail_after_up() { # the release failed after the service switched; the rollback target is
  trap - EXIT   # the release the state still names as current — the one that was serving
  state_set in_progress 'null'
  local back_ref back_kind
  back_ref="$(state_get current.ref)"
  back_kind="$(state_get current.kind)"
  if [ -z "$back_ref" ]; then
    state_set last_failure "{\"utc\": \"$(now_utc)\", \"target\": \"$TARGET\", \"rollback\": \"impossible: no previous release is recorded\", \"stage\": \"${STAGE:-}\"}"
    log_release "utc=$(now_utc)" "digest=$TARGET" "result=failed" "rollback=no-previous-release"
    echo "deploy: NO ROLLBACK — no previous release is recorded; manual recovery required" >&2
    return 0
  fi
  # A source-built image is subject to the same compatibility proof as a digest image:
  # its startup migration does not prove that its application serves the new schema.
  if [ "$ROLLBACK_ALLOWED" != 1 ]; then
    state_set last_failure "{\"utc\": \"$(now_utc)\", \"target\": \"$TARGET\", \"rollback\": \"refused: the schema changed and compatibility was not established\", \"stage\": \"${STAGE:-}\"}"
    log_release "utc=$(now_utc)" "digest=$TARGET" "result=failed" "rollback=refused-schema-incompatible"
    echo "deploy: ROLLBACK REFUSED — the schema changed and the previous image was not proven compatible; manual recovery required, the database was not downgraded" >&2
    return 0
  fi
  note "rolling back to $back_ref ($back_kind)"
  if [ "$back_kind" = digest ]; then
    docker image inspect "$back_ref" >/dev/null 2>&1 \
      && PROD_IMAGE_DIGEST="$back_ref" prod_compose up -d --no-build >/dev/null 2>&1 || rollback_failed
  else
    docker compose -p "$PROJECT" -f "$ROOT/docker-compose.yml" up -d --no-build >/dev/null 2>&1 || rollback_failed
  fi
  wait_ready "$HEALTH_WAIT" || rollback_failed
  wait_container_healthy "$HEALTH_WAIT" || rollback_failed
  smoke_release >/dev/null 2>&1 || rollback_failed
  state_set last_failure "{\"utc\": \"$(now_utc)\", \"target\": \"$TARGET\", \"rollback\": \"restored\", \"stage\": \"${STAGE:-}\"}"
  log_release "utc=$(now_utc)" "digest=$TARGET" "result=failed" "rollback=restored"
  echo "deploy: RELEASE FAILED but the previous release $back_ref was restored and re-verified; the failure stands recorded" >&2
  return 0
}

# ---------------------------------------------------------------- arguments and validation
TARGET=''
EXPECTED_SHA="${DEPLOY_EXPECTED_SHA:-}"
ROLLBACK_COMPATIBLE=0
while [ $# -gt 0 ]; do
  case "$1" in
    --rollback-compatible) ROLLBACK_COMPATIBLE=1 ;;
    -h|--help) sed -n '2,25p' "$0"; exit 0 ;;
    -*) die "unknown option: $1 (see --help)" ;;
    *) [ -n "$TARGET" ] && die "exactly one image digest is allowed"
       TARGET="$1" ;;
  esac
  shift
done

# A registry host may carry a port (a local registry in the disposable checks, a mirrored
# registry later), so the repository pattern allows exactly one optional `:<digits>`.
if [ -n "$EXPECTED_SHA" ]; then
  [[ "$EXPECTED_SHA" =~ ^[0-9a-f]{40}$ ]] \
    || die "DEPLOY_EXPECTED_SHA must be a full 40-character lowercase commit SHA"
fi
[[ "$REPO" =~ ^[a-zA-Z0-9._/-]+(:[0-9]+)?(/[a-zA-Z0-9._/-]+)?$ ]] \
  || die "DEPLOY_IMAGE_REPOSITORY is malformed: $REPO"
SAVED_TARGET="$(state_get in_progress.target)"
if [ -n "$TARGET" ]; then
  [[ "$TARGET" == "$REPO"@sha256:* ]] && [[ "${TARGET#"$REPO"@sha256:}" =~ ^[0-9a-f]{64}$ ]] \
    || die "refuse '$TARGET': only $REPO@sha256:<64 lowercase hex> is accepted (no tags, no other repository)"
fi
if [ -n "$SAVED_TARGET" ]; then
  [[ "$SAVED_TARGET" == "$REPO"@sha256:* ]] && [[ "${SAVED_TARGET#"$REPO"@sha256:}" =~ ^[0-9a-f]{64}$ ]] \
    || die "the recorded in-progress digest is invalid; reconcile state by hand"
  [ -z "$TARGET" ] || [ "$TARGET" = "$SAVED_TARGET" ] \
    || die "the recorded in-progress digest differs from the requested digest; reconcile state by hand"
else
  [ -n "$TARGET" ] || die "exactly one image digest is required"
fi

cd "$ROOT"
docker info >/dev/null 2>&1 || die "the Docker daemon is unreachable"
mkdir -p "$STATE_DIR" && chmod 700 "$STATE_DIR"

# ---------------------------------------------------------------- exclusive host lock
# The automatic trigger (ops/release-trigger.sh) acquires this exact lock before it updates
# the checkout and hands the held descriptor to this script; a manual run still takes the
# lock itself. With DEPLOY_LOCK_HELD=1 the descriptor must be the lock file and already
# locked, otherwise the run is refused before anything changes.
if [ "${DEPLOY_LOCK_HELD:-0}" = 1 ]; then
  INHERITED_LOCK="$(readlink "/proc/$$/fd/9" 2>/dev/null || true)"
  [ -n "$INHERITED_LOCK" ] && [ "$(readlink -f "$INHERITED_LOCK")" = "$(readlink -f "$LOCK_FILE")" ] \
    || die "DEPLOY_LOCK_HELD=1 requires the inherited release lock on fd 9 for $LOCK_FILE; refusing to proceed"
  # A fresh open descriptor must conflict with the inherited one: that proves fd 9
  # already holds the lock instead of merely naming the file.
  exec 8<>"$LOCK_FILE"
  if flock -n 8; then
    flock -u 8
    exec 8>&-
    die "the inherited release lock on fd 9 is not held; refusing to proceed"
  fi
  exec 8>&-
else
  exec 9>"$LOCK_FILE"
  flock -n 9 || die "another release holds $LOCK_FILE; it was left alone and changed nothing"
fi

# ---------------------------------------------------------------- disk preflight
AVAILABLE_MB="$(free_mb)" || die "the free disk space could not be established; refusing to change anything"
[ "$AVAILABLE_MB" -ge "$MIN_FREE_MB" ] \
  || die "only ${AVAILABLE_MB} MB free, the preflight demands ${MIN_FREE_MB} MB for the candidate and the rollback reserve"

# ---------------------------------------------------------------- reconcile state with reality
running_id() {
  local cid
  cid="$(prod_compose ps -q api 2>/dev/null)" || return 1
  [ -n "$cid" ] || return 1
  docker inspect --format '{{.Image}}' "$cid"
}
running_config_image() {
  local cid
  cid="$(prod_compose ps -q api 2>/dev/null)" || return 1
  [ -n "$cid" ] || return 1
  docker inspect --format '{{.Config.Image}}' "$cid"
}

RUNNING_ID="$(running_id || true)"
CURRENT_ID="$(state_get current.image_id)"
CURRENT_REF="$(state_get current.ref)"
CURRENT_KIND="$(state_get current.kind)"
IN_PROGRESS_TARGET="$(state_get in_progress.target)"
RESUME=0

if [ -z "$CURRENT_ID" ] && [ -z "$IN_PROGRESS_TARGET" ]; then  # no recorded state: adopt reality
  if [ -n "$RUNNING_ID" ]; then
    CURRENT_REF="$(running_config_image || echo '')"
    if [[ "$CURRENT_REF" == "$REPO"@sha256:* ]] && [[ "${CURRENT_REF#"$REPO"@sha256:}" =~ ^[0-9a-f]{64}$ ]]; then
      CURRENT_KIND=digest
    else
      CURRENT_KIND=image   # the source-built stack (docker-compose.yml, e.g. ai-researcher:0.1.0)
    fi
    state_set current "{\"kind\": \"$CURRENT_KIND\", \"ref\": \"$CURRENT_REF\", \"image_id\": \"$RUNNING_ID\"}"
    CURRENT_ID="$RUNNING_ID"
    note "adopted the running container as the current release (${CURRENT_REF:-no image name})"
  fi
elif [ -n "$IN_PROGRESS_TARGET" ] && [ -n "$RUNNING_ID" ]; then
  TARGET_IMAGE_ID="$(docker image inspect --format '{{.Id}}' "$IN_PROGRESS_TARGET" 2>/dev/null || true)"
  if [ -n "$TARGET_IMAGE_ID" ] && [ "$TARGET_IMAGE_ID" = "$RUNNING_ID" ] \
     && [ "$CURRENT_ID" = "$RUNNING_ID" ] && [ "$CURRENT_REF" = "$IN_PROGRESS_TARGET" ]; then
    state_set in_progress 'null'
    TARGET="$IN_PROGRESS_TARGET"
    note "the prior attempt had already finalized; checking the current release"
  elif [ -n "$TARGET_IMAGE_ID" ] && [ "$TARGET_IMAGE_ID" = "$RUNNING_ID" ]; then
    TARGET="$IN_PROGRESS_TARGET"
    case "$(state_get in_progress.stage)" in
      compose-up|verification) ;;
      *) die "the target is running but the saved release stage is unsafe; reconcile state by hand" ;;
    esac
    case "$(state_get in_progress.rollback_allowed)" in
      yes) ROLLBACK_ALLOWED=1 ;;
      no) ROLLBACK_ALLOWED=0 ;;
      *) die "the target is running without a recorded rollback decision; reconcile state by hand" ;;
    esac
    RESUME=1
    note "resuming the interrupted release of $TARGET at the verification stage"
  elif [ -n "$CURRENT_ID" ] && [ "$RUNNING_ID" = "$CURRENT_ID" ]; then
    state_set in_progress 'null'
    note "the previous attempt of $IN_PROGRESS_TARGET never switched the service; starting fresh"
  else
    die "the state file is out of step with the running container (in_progress=$IN_PROGRESS_TARGET, running=$RUNNING_ID); reconcile by hand before releasing"
  fi
elif [ -n "$CURRENT_ID" ]; then
  if [ -z "$RUNNING_ID" ]; then
    die "no running api container found for project $PROJECT; the release path never starts from a stopped stack"
  fi
  [ "$RUNNING_ID" = "$CURRENT_ID" ] \
    || die "the state file says current is $CURRENT_ID but the running container is $RUNNING_ID; reconcile by hand before releasing"
fi

if [ "$RESUME" = 0 ]; then
  # ---------------------------------------------------------------- idempotent retry
  if [ "$CURRENT_KIND" = digest ] && [ "$TARGET" = "$CURRENT_REF" ]; then
    if [ -n "$EXPECTED_SHA" ]; then
      IMAGE_REVISION="$(docker image inspect \
        --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' "$TARGET" 2>/dev/null || true)"
      [ "$IMAGE_REVISION" = "$EXPECTED_SHA" ] \
        || die "the current candidate revision '${IMAGE_REVISION:-<missing>}' does not match the requested commit $EXPECTED_SHA; nothing was migrated or switched"
    fi
    note "$TARGET is already the current release; verifying it without restarting"
    START="$(now_mono)"
    wait_ready "$HEALTH_WAIT" || die "$TARGET is the current digest but is not ready"
    log_release "utc=$(now_utc)" "digest=$TARGET" "result=already-current" \
      "health_seconds=$(elapsed "$START" "$(now_mono)")" "pull_seconds=" "pull_result=none"
    echo "deploy: $TARGET is current, healthy and unchanged"
    exit 0
  fi
fi

# ---------------------------------------------------------------- release state: in progress
OLD_REF="$CURRENT_REF"
OLD_KIND="$CURRENT_KIND"
OLD_ID="$CURRENT_ID"
DISK_BEFORE="$AVAILABLE_MB"
if [ "$RESUME" = 1 ]; then
  PULL_SECONDS=resumed
  PULL_RESULT=resumed
  MIGRATION_SECONDS=resumed
  MIGRATION_RESULT=resumed
  STAGE=verification
else
  state_set in_progress "{\"target\": \"$TARGET\", \"stage\": \"pull\", \"started_utc\": \"$(now_utc)\"}"
  STAGE=pull
fi
trap 'state_set last_failure "{\"utc\": \"$(now_utc)\", \"target\": \"$TARGET\", \"stage\": \"${STAGE:-}\"}"; log_release "utc=$(now_utc)" "digest=$TARGET" "result=failed" "stage=${STAGE:-pull}"' EXIT

# ---------------------------------------------------------------- measured pull and migration
if [ "$RESUME" = 0 ]; then
  PULL_START="$(now_mono)"
  if docker image inspect "$TARGET" >/dev/null 2>&1; then
    PULL_RESULT=cached
  else
    PULL_RESULT=downloaded
  fi
  docker pull "$TARGET" >/dev/null \
    || { state_set in_progress 'null'; die "pulling $TARGET failed; the running service was not touched"; }
  PULL_SECONDS="$(elapsed "$PULL_START" "$(now_mono)")"
  note "pull: $PULL_RESULT, ${PULL_SECONDS}"

  if [ -n "$EXPECTED_SHA" ]; then
    STAGE=identity
    CANDIDATE_REVISION="$(docker image inspect \
      --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' "$TARGET" 2>/dev/null || true)"
    [ "$CANDIDATE_REVISION" = "$EXPECTED_SHA" ] \
      || { state_set in_progress 'null'; die "the pulled candidate revision '${CANDIDATE_REVISION:-<missing>}' does not match the requested commit $EXPECTED_SHA; nothing was migrated or switched"; }
    note "candidate revision: matches $EXPECTED_SHA"
  fi

  STAGE=migration
  state_set in_progress.stage '"migration"'
  if ! CURRENT_OUTPUT="$(PROD_IMAGE_DIGEST="$TARGET" prod_compose run --rm --no-deps -T api alembic current 2>/dev/null)"; then
    state_set in_progress 'null'
    die "the database revision could not be read; refusing to migrate"
  fi
  CURRENT_REVISION="$(printf '%s\n' "$CURRENT_OUTPUT" | grep -oP '^\S+' | tail -1 || true)"
  if ! TARGET_OUTPUT="$(PROD_IMAGE_DIGEST="$TARGET" prod_compose run --rm --no-deps -T api alembic heads 2>/dev/null)"; then
    state_set in_progress 'null'
    die "the candidate image could not report its migration head; refusing to migrate"
  fi
  TARGET_REVISION="$(printf '%s\n' "$TARGET_OUTPUT" | grep -oP '^\S+' | tail -1 || true)"
  [ -n "$TARGET_REVISION" ] \
    || { state_set in_progress 'null'; die "the candidate image has no migration head; refusing to migrate"; }

  ROLLBACK_ALLOWED=0
  if [ "$CURRENT_REVISION" = "$TARGET_REVISION" ]; then
    ROLLBACK_ALLOWED=1
    MIGRATION_RESULT=already-at-head
    MIGRATION_SECONDS=0.0s
    note "migration: already at head $TARGET_REVISION; upgrade skipped"
  else
    if [ -n "$CURRENT_ID" ] && [ "$ROLLBACK_COMPATIBLE" != 1 ]; then
      state_set in_progress 'null'
      die "the migration would move the schema from '${CURRENT_REVISION:-<empty>}' to '$TARGET_REVISION' without --rollback-compatible; prove on the dev database that the current image serves with the new schema, then rerun with the flag"
    fi
    [ -n "$CURRENT_ID" ] && ROLLBACK_ALLOWED=1
    MIGRATION_START="$(now_mono)"
    PROD_IMAGE_DIGEST="$TARGET" prod_compose run --rm --no-deps -T api alembic upgrade head >/dev/null \
      || { state_set in_progress 'null'; die "the controlled migration failed; the old container is still serving and the database was not downgraded"; }
    if ! NEW_OUTPUT="$(PROD_IMAGE_DIGEST="$TARGET" prod_compose run --rm --no-deps -T api alembic current 2>/dev/null)"; then
      state_set in_progress 'null'
      die "the database revision could not be confirmed after migrating"
    fi
    NEW_REVISION="$(printf '%s\n' "$NEW_OUTPUT" | grep -oP '^\S+' | tail -1 || true)"
    [ "$NEW_REVISION" = "$TARGET_REVISION" ] \
      || { state_set in_progress 'null'; die "the database reports '${NEW_REVISION:-<empty>}' after migrating; expected '$TARGET_REVISION'"; }
    MIGRATION_RESULT=applied
    MIGRATION_SECONDS="$(elapsed "$MIGRATION_START" "$(now_mono)")"
    note "migration: at head $TARGET_REVISION ($MIGRATION_SECONDS)"
  fi

  if [ "$ROLLBACK_ALLOWED" = 1 ]; then ROLLBACK_STATE=yes; else ROLLBACK_STATE=no; fi
  state_set in_progress "{\"target\": \"$TARGET\", \"stage\": \"compose-up\", \"started_utc\": \"$(now_utc)\", \"rollback_allowed\": \"$ROLLBACK_STATE\"}"
fi

# ---------------------------------------------------------------- switch the service
if [ "$RESUME" = 1 ]; then
  note "the service already runs $TARGET from the interrupted attempt; verifying it"
else
  STAGE=compose-up
  UP_START="$(now_mono)"
  PROD_IMAGE_DIGEST="$TARGET" prod_compose up -d --no-build >/dev/null \
    || { fail_after_up; die "compose up failed; see the rollback record above"; }
  note "compose up: the service switched to $TARGET ($(elapsed "$UP_START" "$(now_mono)"))"
  state_set in_progress.stage '"verification"'
fi

# ---------------------------------------------------------------- verification
STAGE=verification
HEALTH_START="$(now_mono)"
wait_ready "$HEALTH_WAIT" || { fail_after_up; die "readiness did not pass within ${HEALTH_WAIT} attempts; see the rollback record above"; }
note "readiness: healthy after $(elapsed "$HEALTH_START" "$(now_mono)")"
HEALTH_START="$(now_mono)"
wait_container_healthy "$HEALTH_WAIT" \
  || { fail_after_up; die "the container did not report a Docker healthy state within ${HEALTH_WAIT} attempts; see the rollback record above"; }
note "container health: healthy after $(elapsed "$HEALTH_START" "$(now_mono)")"

SMOKE_START="$(now_mono)"
smoke_release || { fail_after_up; die "the release smoke test failed; see the rollback record above"; }
SMOKE_FINISHED_UTC="$(now_utc)"
note "release smoke: passed after $(elapsed "$SMOKE_START" "$(now_mono)")"

# ---------------------------------------------------------------- finalize
STAGE=finalize
[ -n "$OLD_ID" ] && state_set previous "{\"kind\": \"$OLD_KIND\", \"ref\": \"$OLD_REF\", \"image_id\": \"$OLD_ID\"}" || true
NEW_ID="$(docker image inspect --format '{{.Id}}' "$TARGET")"
state_set current "{\"kind\": \"digest\", \"ref\": \"$TARGET\", \"image_id\": \"$NEW_ID\"}"
state_set in_progress 'null'
trap - EXIT

# ---------------------------------------------------------------- retention: only this project's images
USED_IDS="$(docker ps -a -q | xargs -r docker inspect --format '{{.Image}}' | sort -u)"
KEEP_CURRENT="$(docker image inspect --format '{{.Id}}' "$TARGET")"
KEEP_PREVIOUS="$(state_get previous.image_id)"
for image_id in $(docker images --no-trunc --format '{{.Repository}}\t{{.ID}}' \
                 | awk -F'\t' -v repo="$REPO" '$1 == repo {print $2}' | sort -u); do
  [ "$image_id" != "$KEEP_CURRENT" ] || continue
  [ "$image_id" != "$KEEP_PREVIOUS" ] || continue
  printf '%s\n' "$USED_IDS" | grep -qx "$image_id" && continue
  docker rmi "$image_id" >/dev/null 2>&1 && note "retention: removed unused project image ${image_id#sha256:}" || true
done
DISK_AFTER="$(free_mb)"

log_release "utc=$(now_utc)" "digest=$TARGET" "result=success" \
  "pull_seconds=$PULL_SECONDS" "pull_result=$PULL_RESULT" \
  "migration_seconds=$MIGRATION_SECONDS" "migration_result=$MIGRATION_RESULT" \
  "health_seconds=$(elapsed "$HEALTH_START" "$(now_mono)")" \
  "smoke_seconds=$(elapsed "$SMOKE_START" "$(now_mono)")" \
  "smoke_finished_utc=$SMOKE_FINISHED_UTC" \
  "disk_free_mb_before=$DISK_BEFORE" "disk_free_mb_after=$DISK_AFTER"
echo "deploy: RELEASE SUCCESSFUL — $TARGET serves, previous ${OLD_REF:-<none>} is retained for rollback"
echo "deploy: disk ${DISK_BEFORE} -> ${DISK_AFTER} MB free"
