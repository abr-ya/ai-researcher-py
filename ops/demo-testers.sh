#!/usr/bin/env bash
# Run the demo tester operator CLI in a one-off container from the deployed digest.
#
#   ops/demo-testers.sh add alice --days 7
#   ops/demo-testers.sh list
#   ops/demo-testers.sh suspend alice
#   ops/demo-testers.sh activate alice
#   ops/demo-testers.sh revoke alice
#
# Migrations are applied by the release; no credential is passed in arguments or printed.
set -euo pipefail

ROOT="${ROOT:-/opt/ai-researcher}"
STATE="$ROOT/.deploy/release-state.json"
cd "$ROOT"

IMAGE_DIGEST=$(python3 - "$STATE" <<'PY'
import json
import re
import sys

try:
    state = json.load(open(sys.argv[1], encoding="utf-8"))
except Exception:
    raise SystemExit("error: the release state is unavailable")
if state.get("in_progress"):
    raise SystemExit("error: a release is in progress")
current = state.get("current") or {}
reference = current.get("ref", "")
if current.get("kind") != "digest" or not re.fullmatch(
    r"ghcr\.io/abr-ya/ai-researcher-py@sha256:[0-9a-f]{64}", reference
):
    raise SystemExit("error: the release state has no verified digest")
print(reference)
PY
)
export IMAGE_DIGEST

exec docker compose -p ai-researcher -f compose.prod.yml run --rm --no-deps api \
    python -m app.cli.demo_testers "$@"
