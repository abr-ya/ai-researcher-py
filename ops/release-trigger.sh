#!/usr/bin/env bash
# Restricted automatic-release trigger (ops-011).
#
# One root-owned, non-writable file, installed outside the checkout as
# /usr/local/sbin/ai-researcher-release-trigger and used in two modes:
#
#   ai-researcher-release-trigger
#       The SSH forced command, reached through the dedicated github-deploy account and
#       a single sudo rule. It reads SSH_ORIGINAL_COMMAND as untrusted text, accepts
#       exactly "<40-hex-master-sha> <project-ghcr-digest>", and re-executes this file
#       as the `deploy` account with a clean environment and the two validated values
#       as separate arguments. Nothing from the request selects a path, user, script,
#       project, registry or release flag.
#
#   ai-researcher-release-trigger --apply <sha> <digest>
#       Runs as `deploy`: takes the host release lock, requires a clean master checkout,
#       fetches origin master and requires it to equal <sha>, fast-forwards the checkout
#       to that commit, and execs the guarded ops/deploy.sh with the held lock (fd 9)
#       and the expected commit. ops/deploy.sh pulls the image, checks its OCI revision
#       label, migrates, switches, verifies and rolls back under the same guards as a
#       manual digest release. The automatic path never passes --rollback-compatible.
#
# Environment (production defaults are fixed; disposable checks override them):
#   DEPLOY_ROOT          the checkout on the host                   (/opt/ai-researcher)
#   DEPLOY_STATE_DIR     host release state and lock                (<root>/.deploy)
#   TRIGGER_RUNUSER      privilege transition helper                (/usr/sbin/runuser)
#   TRIGGER_DEPLOY_HOME  home directory of the deploy account       (from getent)
set -euo pipefail

readonly DEPLOY_USER="deploy"
readonly BRANCH="master"
readonly BRANCH_REF="refs/heads/master"
readonly REMOTE="origin"
readonly CLEAN_PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
# Exactly "<40 lowercase hex> <ghcr.io/abr-ya/ai-researcher-py@sha256:<64 lowercase hex>>".
readonly REQUEST_PATTERN='^([0-9a-f]{40}) (ghcr\.io/abr-ya/ai-researcher-py@sha256:[0-9a-f]{64})$'
readonly DIGEST_PATTERN='^ghcr\.io/abr-ya/ai-researcher-py@sha256:[0-9a-f]{64}$'

refuse() { echo "release-trigger: refused: $*" >&2; exit 64; }
die()    { echo "release-trigger: FAILED: $*" >&2; exit 1; }
note()   { echo "release-trigger: $*"; }

valid_sha() { [[ "$1" =~ ^[0-9a-f]{40}$ ]]; }

validate_request() { # validate_request <untrusted SSH_ORIGINAL_COMMAND>
  local command="${1-}"
  [ -n "$command" ] || return 1
  case "$command" in
    *[[:cntrl:]]*) return 1 ;;
  esac
  [[ "$command" =~ $REQUEST_PATTERN ]] || return 1
  REQUEST_SHA="${BASH_REMATCH[1]}"
  REQUEST_DIGEST="${BASH_REMATCH[2]}"
}

run_forced_command() { # reached from authorized_keys via sudo; no arguments accepted
  [ "$#" -eq 0 ] || refuse "the forced command takes no arguments"
  local command="${SSH_ORIGINAL_COMMAND-}"
  [ -n "$command" ] || refuse "no release request was supplied"
  validate_request "$command" \
    || refuse "expected exactly '<40-hex master commit sha> <project ghcr digest>' as two tokens"

  local user_home="${TRIGGER_DEPLOY_HOME:-}"
  if [ -z "$user_home" ]; then
    user_home="$(getent passwd "$DEPLOY_USER" 2>/dev/null | cut -d: -f6 || true)"
  fi
  [ -n "$user_home" ] && [ -d "$user_home" ] \
    || refuse "the $DEPLOY_USER account has no existing home directory"

  local self
  self="$(readlink -f "$0")" || refuse "the trigger path could not be resolved"
  local runuser="${TRIGGER_RUNUSER:-/usr/sbin/runuser}"
  [ -x "$runuser" ] || refuse "the privilege transition helper $runuser is unavailable"

  # Clean environment, fixed helper, validated values as separate arguments only.
  exec "$runuser" -u "$DEPLOY_USER" -- /usr/bin/env -i \
    HOME="$user_home" USER="$DEPLOY_USER" LOGNAME="$DEPLOY_USER" \
    PATH="$CLEAN_PATH" LANG=C.UTF-8 \
    "$self" --apply "$REQUEST_SHA" "$REQUEST_DIGEST"
}

apply_release() { # reached as deploy through the root wrapper (or by the operator as deploy)
  [ "$#" -eq 2 ] || die "usage: --apply <sha> <digest>"
  local sha="$1" digest="$2"
  valid_sha "$sha" || die "the requested commit is not a full lowercase 40-hex SHA"
  [[ "$digest" =~ $DIGEST_PATTERN ]] \
    || die "the requested digest is not a project GHCR sha256 digest"

  local root="${DEPLOY_ROOT:-/opt/ai-researcher}"
  local state_dir="${DEPLOY_STATE_DIR:-$root/.deploy}"
  export GIT_TERMINAL_PROMPT=0
  [ -d "$root" ] || die "the checkout $root is missing"
  cd "$root" || die "the checkout $root is not reachable"
  [ -d .git ] || die "$root is not a git checkout"

  mkdir -p "$state_dir" && chmod 700 "$state_dir" \
    || die "the release state directory $state_dir could not be prepared"

  # The lock covers the checkout update and the guarded release; the guarded script
  # receives the already held descriptor instead of taking the lock again.
  exec 9>"$state_dir/lock"
  flock -n 9 || die "another release holds $state_dir/lock; nothing was changed"

  local clean branch
  clean="$(git status --porcelain 2>/dev/null)" || die "the checkout state could not be read"
  [ -z "$clean" ] || die "the checkout is not clean; refusing to update or release"
  branch="$(git symbolic-ref --quiet --short HEAD 2>/dev/null || true)"
  [ "$branch" = "$BRANCH" ] \
    || die "the checkout is not on $BRANCH; refusing to update or release"

  git fetch --no-tags "$REMOTE" "$BRANCH_REF" >/dev/null \
    || die "fetching $BRANCH_REF from $REMOTE failed; nothing was changed"
  local lines remote_sha remote_ref
  lines="$(git ls-remote --refs "$REMOTE" "$BRANCH_REF" 2>/dev/null)" \
    || die "the remote $BRANCH_REF could not be read; nothing was changed"
  [ -n "$lines" ] || die "$REMOTE did not report $BRANCH_REF; nothing was changed"
  [ "$(printf '%s\n' "$lines" | wc -l)" -eq 1 ] \
    || die "$REMOTE did not report exactly one $BRANCH_REF; nothing was changed"
  read -r remote_sha remote_ref <<< "$lines"
  [ "$remote_ref" = "$BRANCH_REF" ] || die "$REMOTE reported an unexpected ref; nothing was changed"
  valid_sha "$remote_sha" || die "$REMOTE reported a malformed $BRANCH head; nothing was changed"
  if [ "$remote_sha" != "$sha" ]; then
    die "stale request: $REMOTE $BRANCH is at ${remote_sha:0:12}, not ${sha:0:12}; nothing was changed"
  fi

  git merge --ff-only "$sha" >/dev/null \
    || die "the checkout cannot fast-forward to $sha; nothing was changed"
  local head
  head="$(git rev-parse HEAD 2>/dev/null || true)"
  [ "$head" = "$sha" ] || die "the checkout is at ${head:-<unknown>} after the update instead of $sha"

  [ -f "$root/ops/deploy.sh" ] || die "ops/deploy.sh is missing from the released checkout"
  note "checkout is at $sha; handing the held release lock to ops/deploy.sh"
  exec env DEPLOY_LOCK_HELD=1 DEPLOY_EXPECTED_SHA="$sha" DEPLOY_STATE_DIR="$state_dir" \
    bash "$root/ops/deploy.sh" "$digest"
}

case "${1-}" in
  --apply)
    shift
    apply_release "$@"
    ;;
  *)
    run_forced_command "$@"
    ;;
esac
