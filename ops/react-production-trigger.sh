#!/usr/bin/env bash
# Restricted React production artifact delivery trigger (ops-017, publish added by ops-018).
#
# One root-owned, non-writable file, installed outside the checkout as
# /usr/local/sbin/ai-researcher-react-production-trigger and used in three modes:
#
#   ai-researcher-react-production-trigger
#       The SSH forced command, reached through the dedicated
#       github-react-production account and a single sudo rule. It reads
#       SSH_ORIGINAL_COMMAND as untrusted text, accepts exactly one of
#       "<40-hex sha> <64-hex sha256> <bytes>" (stage an uploaded archive) or
#       "publish <40-hex sha>" (publish an already staged archive), rejects
#       extra arguments, shell syntax, paths and oversized requests, and
#       re-executes this file as the `deploy` account with a clean environment.
#       The archive itself arrives on stdin and is never interpreted by the
#       root process.
#
#   ai-researcher-react-production-trigger --stage <sha> <sha256> <byte-size>
#       Runs as `deploy`: hands the stream to the root-owned artifact helper,
#       which verifies size, checksum, manifest/source SHA, archive shape and
#       limits, and extracts into /opt/ai-researcher-demo/.staging/<sha>/
#       outside the live tree. Nothing is chowned to root and no arbitrary
#       path is used.
#
#   ai-researcher-react-production-trigger --publish <sha>
#       Runs as `deploy`: verifies that the staged artifact for <sha> exists
#       and that its manifest belongs to <sha>, then executes the root-owned
#       publish-demo.sh copy in --staged mode under the existing host release
#       lock. The client never chooses a path, a script or a flag.
#
#   ai-researcher-react-production-trigger --rollback <sha>
#       Runs as `deploy`: executes the root-owned publisher copy in --rollback
#       mode for a previously published version; the publisher validates that
#       the version exists and switches `current` atomically.
#
# Environment (production defaults are fixed; disposable checks override them):
#   REACT_DELIVERY_HELPER    root-owned artifact helper    (/usr/local/lib/ai-researcher-react-artifact.py)
#   REACT_DELIVERY_PUBLISHER root-owned staged publisher   (/usr/local/sbin/ai-researcher-publish-demo)
#   REACT_DELIVERY_STORE     versioned demo store          (/opt/ai-researcher-demo)
#   TRIGGER_RUNUSER          privilege transition helper   (/usr/sbin/runuser)
#   TRIGGER_DEPLOY_HOME      home directory of deploy      (from getent)
set -euo pipefail

readonly DELIVERY_USER="deploy"
readonly CLEAN_PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
readonly MAX_ARCHIVE_BYTES=33554432
# Exactly "<40 lowercase hex> <64 lowercase hex> <positive canonical byte size>".
readonly UPLOAD_PATTERN='^([0-9a-f]{40}) ([0-9a-f]{64}) ([1-9][0-9]{0,8})$'
# Exactly "publish <40 lowercase hex>" or "rollback <40 lowercase hex>".
readonly PUBLISH_PATTERN='^publish ([0-9a-f]{40})$'
readonly ROLLBACK_PATTERN='^rollback ([0-9a-f]{40})$'

refuse() { echo "react-production-trigger: refused: $*" >&2; exit 64; }
die()    { echo "react-production-trigger: FAILED: $*" >&2; exit 1; }
note()   { echo "react-production-trigger: $*"; }

validate_request() { # validate_request <untrusted SSH_ORIGINAL_COMMAND>
  local command="${1-}"
  [ -n "$command" ] || return 1
  case "$command" in
    *[[:cntrl:]]*) return 1 ;;
  esac
  if [[ "$command" =~ $UPLOAD_PATTERN ]]; then
    REQUEST_MODE="upload"
    REQUEST_SHA="${BASH_REMATCH[1]}"
    REQUEST_CHECKSUM="${BASH_REMATCH[2]}"
    REQUEST_BYTES="${BASH_REMATCH[3]}"
    [ "$REQUEST_BYTES" -ge 1 ] && [ "$REQUEST_BYTES" -le "$MAX_ARCHIVE_BYTES" ]
    return
  fi
  if [[ "$command" =~ $PUBLISH_PATTERN ]]; then
    REQUEST_MODE="publish"
    REQUEST_SHA="${BASH_REMATCH[1]}"
    return 0
  fi
  if [[ "$command" =~ $ROLLBACK_PATTERN ]]; then
    REQUEST_MODE="rollback"
    REQUEST_SHA="${BASH_REMATCH[1]}"
    return 0
  fi
  return 1
}

run_forced_command() { # reached from authorized_keys via sudo; no arguments accepted
  [ "$#" -eq 0 ] || refuse "the forced command takes no arguments"
  local command="${SSH_ORIGINAL_COMMAND-}"
  [ -n "$command" ] || refuse "no demo artifact request was supplied"
  validate_request "$command" \
    || refuse "expected exactly '<40-hex sha> <64-hex sha256> <byte-size>' (size up to $MAX_ARCHIVE_BYTES bytes), 'publish <40-hex sha>' or 'rollback <40-hex sha>'"

  local user_home="${TRIGGER_DEPLOY_HOME:-}"
  if [ -z "$user_home" ]; then
    user_home="$(getent passwd "$DELIVERY_USER" 2>/dev/null | cut -d: -f6 || true)"
  fi
  [ -n "$user_home" ] && [ -d "$user_home" ] \
    || refuse "the $DELIVERY_USER account has no existing home directory"

  local self
  self="$(readlink -f "$0")" || refuse "the trigger path could not be resolved"
  local runuser="${TRIGGER_RUNUSER:-/usr/sbin/runuser}"
  [ -x "$runuser" ] || refuse "the privilege transition helper $runuser is unavailable"

  # The SSH forced command starts in the gateway account's home directory,
  # which the deploy account may not be able to traverse. Leave it before
  # dropping privileges so the child commands never inherit that working
  # directory (find and other tools fail when restoring it).
  cd /

  # Clean environment, fixed helper, validated values as separate arguments only.
  # stdin is left untouched for the archive stream.
  if [ "$REQUEST_MODE" = "publish" ]; then
    exec "$runuser" -u "$DELIVERY_USER" -- /usr/bin/env -i \
      HOME="$user_home" USER="$DELIVERY_USER" LOGNAME="$DELIVERY_USER" \
      PATH="$CLEAN_PATH" LANG=C.UTF-8 \
      "$self" --publish "$REQUEST_SHA"
  fi
  if [ "$REQUEST_MODE" = "rollback" ]; then
    exec "$runuser" -u "$DELIVERY_USER" -- /usr/bin/env -i \
      HOME="$user_home" USER="$DELIVERY_USER" LOGNAME="$DELIVERY_USER" \
      PATH="$CLEAN_PATH" LANG=C.UTF-8 \
      "$self" --rollback "$REQUEST_SHA"
  fi
  exec "$runuser" -u "$DELIVERY_USER" -- /usr/bin/env -i \
    HOME="$user_home" USER="$DELIVERY_USER" LOGNAME="$DELIVERY_USER" \
    PATH="$CLEAN_PATH" LANG=C.UTF-8 \
    "$self" --stage "$REQUEST_SHA" "$REQUEST_CHECKSUM" "$REQUEST_BYTES"
}

stage_archive() { # reached as deploy through the root wrapper
  [ "$#" -eq 3 ] || die "usage: --stage <sha> <sha256> <byte-size>"
  local sha="$1" checksum="$2" bytes="$3"
  [[ "$sha" =~ ^[0-9a-f]{40}$ ]] || die "the requested commit is not a full lowercase 40-hex SHA"
  [[ "$checksum" =~ ^[0-9a-f]{64}$ ]] || die "the requested checksum is not a 64-hex sha256 digest"
  [[ "$bytes" =~ ^[1-9][0-9]{0,8}$ ]] || die "the byte size must be a positive integer"
  [ "$bytes" -ge 1 ] && [ "$bytes" -le "$MAX_ARCHIVE_BYTES" ] \
    || die "the byte size must be between 1 and $MAX_ARCHIVE_BYTES"

  local helper="${REACT_DELIVERY_HELPER:-/usr/local/lib/ai-researcher-react-artifact.py}"
  local store="${REACT_DELIVERY_STORE:-/opt/ai-researcher-demo}"
  [ -f "$helper" ] || die "the demo artifact helper $helper is missing"
  command -v python3 >/dev/null 2>&1 || die "python3 is unavailable"

  note "accepting demo archive for $sha ($bytes bytes)"
  exec python3 "$helper" stage \
    --store "$store" --sha "$sha" --checksum "$checksum" --bytes "$bytes"
}

publish_staged() { # reached as deploy through the root wrapper
  [ "$#" -eq 1 ] || die "usage: --publish <sha>"
  local sha="$1"
  [[ "$sha" =~ ^[0-9a-f]{40}$ ]] || die "the requested commit is not a full lowercase 40-hex SHA"

  local store="${REACT_DELIVERY_STORE:-/opt/ai-researcher-demo}"
  local stage="$store/.staging/$sha"
  [ -d "$stage" ] && [ ! -L "$stage" ] \
    || die "no staged demo artifact exists for $sha"
  [ -f "$stage/manifest.json" ] && [ ! -L "$stage/manifest.json" ] \
    || die "the staged artifact for $sha has no regular manifest.json"
  command -v python3 >/dev/null 2>&1 || die "python3 is unavailable"

  # The staging directory is chosen by the trigger, not by the client; the
  # manifest must belong to the requested commit before anything is published.
  python3 - "$stage/manifest.json" "$sha" <<'PY' || die "the staged artifact for $sha is not verified"
import json
import sys
from pathlib import Path

manifest_path = Path(sys.argv[1])
try:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
    raise SystemExit(f"staged manifest.json is invalid: {exc}")
if not isinstance(manifest, dict) or manifest.get("source_sha") != sys.argv[2]:
    raise SystemExit("staged manifest does not belong to the requested commit")
PY

  local publisher="${REACT_DELIVERY_PUBLISHER:-/usr/local/sbin/ai-researcher-publish-demo}"
  [ -f "$publisher" ] || die "the root-owned publisher $publisher is missing"
  note "publishing the staged demo artifact for $sha"
  # The publisher takes the existing host release lock and switches `current`
  # atomically; it re-verifies the staged directory itself. The client never
  # chose this path, script or flag.
  exec "$publisher" --staged "$stage"
}

rollback_published() { # reached as deploy through the root wrapper
  [ "$#" -eq 1 ] || die "usage: --rollback <sha>"
  local sha="$1"
  [[ "$sha" =~ ^[0-9a-f]{40}$ ]] || die "the requested commit is not a full lowercase 40-hex SHA"

  local publisher="${REACT_DELIVERY_PUBLISHER:-/usr/local/sbin/ai-researcher-publish-demo}"
  [ -f "$publisher" ] || die "the root-owned publisher $publisher is missing"
  note "rolling back the demo to published version $sha"
  exec "$publisher" --rollback "$sha"
}

case "${1-}" in
  --stage)
    shift
    stage_archive "$@"
    ;;
  --publish)
    shift
    publish_staged "$@"
    ;;
  --rollback)
    shift
    rollback_published "$@"
    ;;
  *)
    run_forced_command "$@"
    ;;
esac
