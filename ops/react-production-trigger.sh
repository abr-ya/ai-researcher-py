#!/usr/bin/env bash
# Restricted React production artifact delivery trigger (ops-017).
#
# One root-owned, non-writable file, installed outside the checkout as
# /usr/local/sbin/ai-researcher-react-production-trigger and used in two modes:
#
#   ai-researcher-react-production-trigger
#       The SSH forced command, reached through the dedicated
#       github-react-production account and a single sudo rule. It reads
#       SSH_ORIGINAL_COMMAND as untrusted text, accepts exactly
#       "<40-hex sha> <64-hex sha256> <bytes>", rejects extra arguments, shell
#       syntax, paths and oversized requests, and re-executes this file as the
#       `deploy` account with a clean environment. The archive itself arrives
#       on stdin and is never interpreted by the root process.
#
#   ai-researcher-react-production-trigger --stage <sha> <sha256> <byte-size>
#       Runs as `deploy`: hands the stream to the root-owned artifact helper,
#       which verifies size, checksum, manifest/source SHA, archive shape and
#       limits, and extracts into /opt/ai-researcher-demo/.staging/<sha>/
#       outside the live tree. Nothing is chowned to root and no arbitrary
#       path is used.
#
# Environment (production defaults are fixed; disposable checks override them):
#   REACT_DELIVERY_HELPER  root-owned artifact helper      (/usr/local/lib/ai-researcher-react-artifact.py)
#   REACT_DELIVERY_STORE   versioned demo store            (/opt/ai-researcher-demo)
#   TRIGGER_RUNUSER        privilege transition helper     (/usr/sbin/runuser)
#   TRIGGER_DEPLOY_HOME    home directory of deploy        (from getent)
set -euo pipefail

readonly DELIVERY_USER="deploy"
readonly CLEAN_PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
readonly MAX_ARCHIVE_BYTES=33554432
# Exactly "<40 lowercase hex> <64 lowercase hex> <positive canonical byte size>".
readonly REQUEST_PATTERN='^([0-9a-f]{40}) ([0-9a-f]{64}) ([1-9][0-9]{0,8})$'

refuse() { echo "react-production-trigger: refused: $*" >&2; exit 64; }
die()    { echo "react-production-trigger: FAILED: $*" >&2; exit 1; }
note()   { echo "react-production-trigger: $*"; }

validate_request() { # validate_request <untrusted SSH_ORIGINAL_COMMAND>
  local command="${1-}"
  [ -n "$command" ] || return 1
  case "$command" in
    *[[:cntrl:]]*) return 1 ;;
  esac
  [[ "$command" =~ $REQUEST_PATTERN ]] || return 1
  REQUEST_SHA="${BASH_REMATCH[1]}"
  REQUEST_CHECKSUM="${BASH_REMATCH[2]}"
  REQUEST_BYTES="${BASH_REMATCH[3]}"
  [ "$REQUEST_BYTES" -ge 1 ] && [ "$REQUEST_BYTES" -le "$MAX_ARCHIVE_BYTES" ]
}

run_forced_command() { # reached from authorized_keys via sudo; no arguments accepted
  [ "$#" -eq 0 ] || refuse "the forced command takes no arguments"
  local command="${SSH_ORIGINAL_COMMAND-}"
  [ -n "$command" ] || refuse "no demo artifact request was supplied"
  validate_request "$command" \
    || refuse "expected exactly '<40-hex sha> <64-hex sha256> <byte-size>' with a size up to $MAX_ARCHIVE_BYTES bytes"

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

  # Clean environment, fixed helper, validated values as separate arguments only.
  # stdin is left untouched for the archive stream.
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

case "${1-}" in
  --stage)
    shift
    stage_archive "$@"
    ;;
  *)
    run_forced_command "$@"
    ;;
esac
