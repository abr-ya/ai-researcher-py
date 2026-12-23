#!/usr/bin/env bash
# Publish the built demo client to a versioned host directory outside the checkout.
#
#   ops/publish-demo.sh              publish demo/dist from a clean checkout at HEAD
#   ops/publish-demo.sh --rollback <sha>
#
# The script does not build and never touches the API container or database. Each published
# version lives under /opt/ai-researcher-demo/versions/<full-git-sha>/ with a manifest.json,
# and /opt/ai-researcher-demo/current is switched with an atomic symlink rename.
#
# Environment (the defaults are production; disposable checks override them):
#   DEMO_PUBLISH_DIR     root holding versions/ and current
#   DEMO_PUBLISH_OWNER   owner:group applied to the published version (default deploy:deploy)
set -euo pipefail

ROOT="${ROOT:-$(cd "$(dirname "$0")/.." && pwd)}"
STORE="${DEMO_PUBLISH_DIR:-/opt/ai-researcher-demo}"
VERSIONS="$STORE/versions"
CURRENT="$STORE/current"
OWNER="${DEMO_PUBLISH_OWNER:-deploy:deploy}"
TMP=''
TMP_LINK=''

die() { echo "publish-demo: $*" >&2; exit 1; }
cleanup() {
  [ -z "$TMP" ] || rm -rf -- "$TMP"
  [ -z "$TMP_LINK" ] || rm -f -- "$TMP_LINK"
}
trap cleanup EXIT

switch_current() { # switch_current <full-git-sha>
  local version="$1"
  TMP_LINK="$STORE/.current.$$"
  rm -f -- "$TMP_LINK"
  ln -s "versions/$version" "$TMP_LINK"
  mv -Tf -- "$TMP_LINK" "$CURRENT"
  TMP_LINK=''
}

if [ "${1:-}" = "--rollback" ]; then
  [ $# -eq 2 ] || die "usage: ops/publish-demo.sh --rollback <full-git-sha>"
  VERSION="$2"
  [[ "$VERSION" =~ ^[0-9a-f]{40}$ ]] || die "rollback requires a full 40-character git SHA"
  [ -d "$VERSIONS/$VERSION" ] && [ -f "$VERSIONS/$VERSION/manifest.json" ] \
    || die "version $VERSION is not published in $VERSIONS"
  switch_current "$VERSION"
  echo "publish-demo: current -> $VERSION"
  exit 0
fi

[ $# -eq 0 ] || die "usage: ops/publish-demo.sh [--rollback <full-git-sha>]"

git -C "$ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1 \
  || die "$ROOT is not a git checkout"
[ -z "$(git -C "$ROOT" status --porcelain --untracked-files=normal)" ] \
  || die "checkout $ROOT is not clean"
VERSION="$(git -C "$ROOT" rev-parse HEAD)"
[[ "$VERSION" =~ ^[0-9a-f]{40}$ ]] || die "could not resolve the full HEAD SHA"

DIST="$ROOT/demo/dist"
[ -d "$DIST" ] && [ -f "$DIST/index.html" ] \
  || die "demo/dist is missing; build the client first (cd demo && npm ci && npm run build)"

mkdir -p -- "$VERSIONS"
[ ! -e "$VERSIONS/$VERSION" ] && [ ! -L "$VERSIONS/$VERSION" ] \
  || die "version $VERSION already exists; refusing to overwrite"

TMP="$(mktemp -d "$VERSIONS/.${VERSION}.XXXXXX")"
cp -a -- "$DIST/." "$TMP/"
python3 - "$TMP/manifest.json" "$VERSION" <<'PY'
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

path = Path(sys.argv[1])
version = sys.argv[2]
payload = {
    "source_sha": version,
    "published_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
}
path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
PY

find "$TMP" -type d -exec chmod 755 {} +
find "$TMP" -type f -exec chmod 644 {} +
chown -R -- "$OWNER" "$TMP"

mv -T -- "$TMP" "$VERSIONS/$VERSION"
TMP=''
switch_current "$VERSION"
echo "publish-demo: published $VERSION; current -> $VERSION"
