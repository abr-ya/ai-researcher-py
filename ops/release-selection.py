#!/usr/bin/env python3
"""Select selective API/demo release targets and manage release-state artifacts.

The selection job reads the last-deployed revision of each component from the latest
non-expired GitHub Actions state artifact, validates that each recorded revision is an
ancestor of the verified master head, and classifies the changed paths since each
component's own last-deployed revision using the DEP-001 audited path sets.

Commands:
  write-state     write one component's immutable state JSON for artifact upload/seeding
  fetch-state     fetch the latest non-expired state artifact from the GitHub API
  select          validate state and emit the component targets for one verified head
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import UTC, datetime
from pathlib import Path

SHA_PATTERN = re.compile(r"^[0-9a-f]{40}$")
DIGEST_PATTERN = re.compile(r"^ghcr\.io/[A-Za-z0-9._/-]+@sha256:[0-9a-f]{64}$")
REPOSITORY_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
COMPONENTS = ("api", "demo")
DOC_EXACT = frozenset({"README.md", "AGENTS.md"})
DOC_PREFIXES = ("docs/", "openspec/")
SHARED_EXACT = frozenset({"app/schemas/demo.py", "ops/nginx/ai-researcher.conf"})
SHARED_PREFIXES = ("app/api/demo/", "ops/", ".github/")
API_EXACT = frozenset({"pyproject.toml", "uv.lock"})
API_PREFIXES = ("app/", "migrations/", "tests/", "docker/")


class SelectionError(Exception):
    """A safe release-selection error with a fixed message."""


def _sha(value: object, name: str) -> str:
    if not isinstance(value, str) or not SHA_PATTERN.fullmatch(value):
        raise SelectionError(f"{name} must be a full lowercase 40-character git SHA")
    return value


def _digest(value: object) -> str:
    if not isinstance(value, str) or not DIGEST_PATTERN.fullmatch(value):
        raise SelectionError(
            "digest must be a project GHCR sha256 digest (ghcr.io/<owner>/<repo>@sha256:<64 hex>)"
        )
    return value


def _now_utc() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def classify_path(path: str) -> str:
    """Return docs, demo, api or shared for one repository-relative path."""
    cleaned = path.strip()
    if not cleaned or cleaned.startswith("/") or ".." in cleaned.split("/"):
        raise SelectionError(f"invalid changed path: {path!r}")
    if cleaned in DOC_EXACT or cleaned.startswith(DOC_PREFIXES):
        return "docs"
    if cleaned.startswith("demo/"):
        return "demo"
    if cleaned in SHARED_EXACT or cleaned.startswith(SHARED_PREFIXES):
        return "shared"
    if cleaned in API_EXACT or cleaned.startswith(API_PREFIXES):
        return "api"
    # Unknown inputs are release/shared infrastructure: deploy both rather than guess.
    return "shared"


def select_targets(paths: list[str]) -> set[str]:
    """Classify changed paths into the component targets they require."""
    targets: set[str] = set()
    for path in paths:
        kind = classify_path(path)
        if kind == "docs":
            continue
        if kind == "demo":
            targets.add("demo")
        elif kind == "api":
            targets.add("api")
        else:
            targets.update(COMPONENTS)
    return targets


def _validate_state(data: object, component: str) -> dict[str, object]:
    if not isinstance(data, dict):
        raise SelectionError(f"{component} release state must be a JSON object")
    if data.get("schema") != 1:
        raise SelectionError(f"{component} release state must have schema 1")
    if data.get("component") != component:
        raise SelectionError(f"{component} release state names a different component")
    sha = _sha(data.get("sha"), f"{component} state sha")
    recorded_at = data.get("recorded_at")
    if not isinstance(recorded_at, str) or not recorded_at.endswith("Z"):
        raise SelectionError(f"{component} release state must have a UTC recorded_at")
    normalized: dict[str, object] = {
        "schema": 1,
        "component": component,
        "sha": sha,
        "recorded_at": recorded_at,
    }
    if component == "api":
        normalized["digest"] = _digest(data.get("digest"))
    elif "digest" in data:
        raise SelectionError("demo release state must not carry a digest")
    return normalized


def _read_state(path: Path, component: str) -> dict[str, object]:
    if not path.is_file():
        raise SelectionError(
            f"{component} release state artifact is missing ({path}); seed or reconcile state first"
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SelectionError(f"{component} release state is invalid: {exc}") from exc
    return _validate_state(data, component)


def _git(repo_root: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo_root), *arguments],
        capture_output=True,
        text=True,
        check=False,
    )


def _validate_ancestry(repo_root: Path, state_sha: str, head: str, component: str) -> None:
    commit = _git(repo_root, "cat-file", "-e", f"{state_sha}^{{commit}}")
    if commit.returncode != 0:
        raise SelectionError(
            f"{component} last-deployed revision {state_sha} is not present in the repository"
        )
    ancestor = _git(repo_root, "merge-base", "--is-ancestor", state_sha, head)
    if ancestor.returncode != 0:
        raise SelectionError(
            f"{component} last-deployed revision {state_sha} is not an ancestor of {head}"
        )


def _changed_files(repo_root: Path, old_sha: str, head: str) -> list[str]:
    result = _git(repo_root, "diff", "--name-only", f"{old_sha}..{head}")
    if result.returncode != 0:
        raise SelectionError(f"could not read changed files: {result.stderr.strip()}")
    return [line for line in result.stdout.splitlines() if line.strip()]


def write_state(args: argparse.Namespace) -> int:
    component = args.component
    if component not in COMPONENTS:
        raise SelectionError("component must be api or demo")
    sha = _sha(args.sha, "sha")
    payload: dict[str, object] = {
        "schema": 1,
        "component": component,
        "sha": sha,
        "recorded_at": _now_utc(),
    }
    if component == "api":
        if not args.digest:
            raise SelectionError("api state requires --digest")
        payload["digest"] = _digest(args.digest)
    elif args.digest:
        raise SelectionError("demo state takes no --digest")
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(payload, sort_keys=True))
    return 0


class _StripAuthOnCrossHostRedirect(urllib.request.HTTPRedirectHandler):
    """Do not forward the GitHub Authorization header to a signed redirect target."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected is not None:
            old_host = urllib.parse.urlsplit(req.full_url).netloc
            new_host = urllib.parse.urlsplit(newurl).netloc
            if old_host != new_host:
                redirected.remove_header("Authorization")
        return redirected


def _api_headers(token: str) -> dict[str, str]:
    return {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def _get_json(url: str, token: str) -> dict:
    request = urllib.request.Request(url, headers=_api_headers(token))
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.load(response)
    except (OSError, ValueError, urllib.error.URLError) as exc:
        raise SelectionError(f"could not read release state artifacts: {exc}") from exc
    if not isinstance(data, dict):
        raise SelectionError("the release state artifact listing is not a JSON object")
    return data


def fetch_state(args: argparse.Namespace) -> int:
    if not REPOSITORY_PATTERN.fullmatch(args.repository):
        raise SelectionError("repository must be owner/name")
    if not args.token:
        raise SelectionError("a GitHub token is required to read release state artifacts")
    if not args.artifact_name:
        raise SelectionError("artifact name is required")
    base = (args.api_url or os.environ.get("GITHUB_API_URL") or "https://api.github.com").rstrip("/")
    artifacts: list[dict] = []
    for page in range(1, 11):
        query = urllib.parse.urlencode({"per_page": 100, "page": page})
        data = _get_json(
            f"{base}/repos/{args.repository}/actions/artifacts?{query}", args.token
        )
        batch = data.get("artifacts", [])
        if not isinstance(batch, list):
            raise SelectionError("the release state artifact listing is malformed")
        artifacts.extend(
            artifact
            for artifact in batch
            if isinstance(artifact, dict)
            and artifact.get("name") == args.artifact_name
            and artifact.get("expired") is False
        )
        if len(batch) < 100:
            break
    if not artifacts:
        raise SelectionError(
            "no non-expired release state artifact named "
            f"{args.artifact_name}; seed or reconcile state first"
        )
    artifacts.sort(
        key=lambda artifact: (str(artifact.get("created_at", "")), int(artifact.get("id", 0))),
        reverse=True,
    )
    chosen = artifacts[0]
    archive_url = chosen.get("archive_download_url")
    if not isinstance(archive_url, str) or not archive_url.startswith("http"):
        raise SelectionError("the release state artifact has no download URL")
    request = urllib.request.Request(archive_url, headers=_api_headers(args.token))
    opener = urllib.request.build_opener(_StripAuthOnCrossHostRedirect())
    try:
        with opener.open(request, timeout=30) as response:
            archive_bytes = response.read()
    except (OSError, urllib.error.URLError) as exc:
        raise SelectionError(f"could not download release state artifact: {exc}") from exc
    try:
        with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
            json_members = [
                name
                for name in archive.namelist()
                if name.endswith(".json") and not name.endswith("/")
            ]
            if len(json_members) != 1:
                raise SelectionError("release state artifact must carry exactly one JSON file")
            raw = archive.read(json_members[0])
            data = json.loads(raw.decode("utf-8"))
    except (zipfile.BadZipFile, KeyError, OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SelectionError(f"release state artifact is invalid: {exc}") from exc
    normalized = _validate_state(data, args.component)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(normalized, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(normalized, sort_keys=True))
    return 0


def select(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo_root)
    head = _sha(args.head, "head")
    master = _sha(args.master_sha, "master-sha")
    if head != master:
        raise SelectionError(
            f"stale release: head {head} does not match origin/master {master}"
        )
    api_state = _read_state(Path(args.api_state), "api")
    demo_state = _read_state(Path(args.demo_state), "demo")
    api_previous = str(api_state["sha"])
    demo_previous = str(demo_state["sha"])
    _validate_ancestry(repo_root, api_previous, head, "api")
    _validate_ancestry(repo_root, demo_previous, head, "demo")
    api_files = _changed_files(repo_root, api_previous, head)
    demo_files = _changed_files(repo_root, demo_previous, head)
    api_targets = select_targets(api_files)
    demo_targets = select_targets(demo_files)
    api_selected = "api" in api_targets
    demo_selected = "demo" in demo_targets
    result = {
        "head": head,
        "api": api_selected,
        "demo": demo_selected,
        "api_previous_sha": api_previous,
        "demo_previous_sha": demo_previous,
        "api_changed_files": api_files,
        "demo_changed_files": demo_files,
    }
    if args.github_output:
        with open(args.github_output, "a", encoding="utf-8") as stream:
            stream.write(f"api={'true' if api_selected else 'false'}\n")
            stream.write(f"demo={'true' if demo_selected else 'false'}\n")
            stream.write(f"api_previous_sha={api_previous}\n")
            stream.write(f"demo_previous_sha={demo_previous}\n")
    if args.summary_path:
        lines = [
            "## Release selection",
            "",
            f"- Verified head: `{head}`",
            f"- API last deployed: `{api_previous}` -> target: "
            f"{'yes' if api_selected else 'no'}",
            f"- Demo last deployed: `{demo_previous}` -> target: "
            f"{'yes' if demo_selected else 'no'}",
        ]
        if api_files:
            lines.append(f"- API range files: {', '.join(api_files)}")
        if demo_files:
            lines.append(f"- Demo range files: {', '.join(demo_files)}")
        with open(args.summary_path, "a", encoding="utf-8") as stream:
            stream.write("\n".join(lines) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    write = commands.add_parser("write-state", help="write one component release state JSON")
    write.add_argument("--component", choices=COMPONENTS, required=True)
    write.add_argument("--sha", required=True)
    write.add_argument("--digest", default="")
    write.add_argument("--output", required=True)
    write.set_defaults(handler=write_state)

    fetch = commands.add_parser("fetch-state", help="fetch the latest release state artifact")
    fetch.add_argument("--repository", required=True)
    fetch.add_argument("--token", required=True)
    fetch.add_argument("--component", choices=COMPONENTS, required=True)
    fetch.add_argument("--artifact-name", required=True)
    fetch.add_argument("--output", required=True)
    fetch.add_argument("--api-url", default="")
    fetch.set_defaults(handler=fetch_state)

    choose = commands.add_parser("select", help="select component targets for one head")
    choose.add_argument("--repo-root", required=True)
    choose.add_argument("--head", required=True)
    choose.add_argument("--master-sha", required=True)
    choose.add_argument("--api-state", required=True)
    choose.add_argument("--demo-state", required=True)
    choose.add_argument("--github-output", default="")
    choose.add_argument("--summary-path", default="")
    choose.set_defaults(handler=select)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return int(args.handler(args))
    except SelectionError as error:
        print(f"release-selection: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
