#!/usr/bin/env bash
# Publish the built demo client to a versioned host directory outside the checkout.
#
#   ops/publish-demo.sh              publish demo/dist from a clean checkout at HEAD
#   ops/publish-demo.sh --staged <dir>
#                                    publish a verified *.staging/<sha>/ directory without
#                                    needing a checkout or Node.js on the host
#   ops/publish-demo.sh --rollback <sha>
#
# The script does not build and never touches the API container or database. Each published
# version lives under /opt/ai-researcher-demo/versions/<full-git-sha>/ with a manifest.json,
# and /opt/ai-researcher-demo/current is switched with an atomic symlink rename.
#
# Environment (the defaults are production; disposable checks override them):
#   DEMO_PUBLISH_DIR     root holding versions/ and current
#   DEMO_PUBLISH_OWNER   owner:group applied to the published version (default deploy:deploy)
#   DEMO_HOST_LOCK       host release lock used by staged publication
#                        (default /opt/ai-researcher/.deploy/lock)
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

validate_staged_dir() { # validate_staged_dir <staged-dir> -> prints source_sha
  python3 - "$1" <<'PY'
import json
import os
import re
import stat
import sys
from pathlib import Path

stage = Path(sys.argv[1])
if stage.is_symlink() or not stage.is_dir():
    raise SystemExit(f"staged directory is missing or not a directory: {stage}")
manifest_path = stage / "manifest.json"
if manifest_path.is_symlink() or not manifest_path.is_file():
    raise SystemExit("staged directory is missing a regular manifest.json")
try:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
    raise SystemExit(f"staged manifest.json is invalid: {exc}")
if not isinstance(manifest, dict):
    raise SystemExit("staged manifest.json must be an object")
source_sha = manifest.get("source_sha")
if not isinstance(source_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", source_sha):
    raise SystemExit("staged manifest has no valid source_sha")
build = manifest.get("build")
if not isinstance(build, dict) or not build:
    raise SystemExit("staged manifest has no build metadata")
if not all(
    isinstance(key, str) and key and isinstance(value, str) and value
    for key, value in build.items()
):
    raise SystemExit("staged manifest build metadata is malformed")
index = stage / "index.html"
if index.is_symlink() or not index.is_file():
    raise SystemExit("staged directory is missing a regular index.html")
count = 0
total = 0
for root, dirnames, filenames in os.walk(stage, followlinks=False):
    root_path = Path(root)
    for name in list(dirnames):
        path = root_path / name
        if path.is_symlink():
            raise SystemExit(f"staged directory contains a symlink: {path}")
    for name in filenames:
        path = root_path / name
        mode = path.lstat().st_mode
        if not stat.S_ISREG(mode):
            raise SystemExit(f"staged directory contains a non-regular file: {path}")
        count += 1
        total += path.stat().st_size
        if count > 5000 or total > 64 * 1024 * 1024:
            raise SystemExit("staged directory exceeds the artifact limits")
print(source_sha)
PY
}

content_digest() { # content_digest <dir> -> stable digest of payload excluding root manifest.json
  python3 - "$1" <<'PY'
import hashlib
import sys
from pathlib import Path

root = Path(sys.argv[1])
if root.is_symlink() or not root.is_dir():
    raise SystemExit(f"publication input is not a directory: {root}")
digest = hashlib.sha256()
for path in sorted(root.rglob("*"), key=lambda item: item.relative_to(root).as_posix()):
    relative = path.relative_to(root).as_posix()
    if relative == "manifest.json":
        continue
    if path.is_symlink():
        raise SystemExit(f"publication input contains a symlink: {path}")
    if path.is_dir():
        digest.update(b"D\0" + relative.encode("utf-8") + b"\0")
    elif path.is_file():
        digest.update(b"F\0" + relative.encode("utf-8") + b"\0")
        digest.update(path.read_bytes())
        digest.update(b"\0")
    else:
        raise SystemExit(f"publication input contains a non-regular file: {path}")
print(digest.hexdigest())
PY
}

publish_staged() { # publish_staged <staged-dir>
  local stage="$1"
  local lock="${DEMO_HOST_LOCK:-${DEPLOY_STATE_DIR:-/opt/ai-researcher/.deploy}/lock}"
  mkdir -p -- "$(dirname -- "$lock")" || die "cannot prepare host lock directory for $lock"
  exec 9>"$lock"
  flock -n 9 || die "another host release holds $lock; demo publication was not started"

  [ -d "$stage" ] && [ ! -L "$stage" ] \
    || die "staged directory is missing or not a directory: $stage"
  VERSION="$(validate_staged_dir "$stage")" || die "staged directory failed verification"
  [[ "$VERSION" =~ ^[0-9a-f]{40}$ ]] || die "staged manifest source_sha is malformed"

  mkdir -p -- "$VERSIONS"
  if [ -e "$VERSIONS/$VERSION" ] || [ -L "$VERSIONS/$VERSION" ]; then
    [ -d "$VERSIONS/$VERSION" ] && [ ! -L "$VERSIONS/$VERSION" ] \
      || die "version $VERSION path is not a directory; refusing to overwrite"
    [ -f "$VERSIONS/$VERSION/manifest.json" ] && [ ! -L "$VERSIONS/$VERSION/manifest.json" ] \
      || die "version $VERSION has no publication manifest"
    python3 - "$VERSIONS/$VERSION/manifest.json" "$VERSION" <<'PY' || die "version $VERSION manifest is invalid"
import json
import sys
from pathlib import Path

manifest = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
if not isinstance(manifest, dict) or manifest.get("source_sha") != sys.argv[2]:
    raise SystemExit("existing version manifest does not match the requested SHA")
PY
    existing_digest="$(content_digest "$VERSIONS/$VERSION")" \
      || die "existing version $VERSION content could not be verified"
    staged_digest="$(content_digest "$stage")" \
      || die "staged directory content could not be verified"
    [ "$existing_digest" = "$staged_digest" ] \
      || die "version $VERSION already exists with different content; refusing to overwrite"
    switch_current "$VERSION"
    echo "publish-demo: reused $VERSION; current -> $VERSION"
    return 0
  fi

  TMP="$(mktemp -d "$VERSIONS/.${VERSION}.XXXXXX")"
  cp -a -- "$stage/." "$TMP/"
  rm -f -- "$TMP/manifest.json"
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

if [ "${1:-}" = "--staged" ]; then
  [ $# -eq 2 ] || die "usage: ops/publish-demo.sh --staged <dir>"
  publish_staged "$2"
  exit 0
fi

[ $# -eq 0 ] || die "usage: ops/publish-demo.sh [--staged <dir> | --rollback <full-git-sha>]"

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
