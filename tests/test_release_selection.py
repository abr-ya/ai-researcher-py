"""Offline checks of selective release target selection and state artifacts."""

import json
import subprocess
import sys
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "ops" / "release-selection.py"
DIGEST = "ghcr.io/abr-ya/ai-researcher-py@sha256:" + "a" * 64
OTHER_SHA = "b" * 40


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _commit(repo: Path, files: dict[str, str], message: str = "change") -> str:
    for name, content in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


def _repo(tmp_path: Path) -> tuple[Path, str]:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "release-check@example.invalid")
    _git(repo, "config", "user.name", "Release Check")
    base = _commit(
        repo,
        {
            "README.md": "# base\n",
            "demo/src/App.tsx": "export const app = 1;\n",
            "app/main.py": "def main(): pass\n",
            "app/api/demo/session.py": "def session(): pass\n",
            "app/schemas/demo.py": "class Demo: pass\n",
            "docs/deployment.md": "# docs\n",
            "ops/nginx/ai-researcher.conf": "server {}\n",
        },
        "base",
    )
    return repo, base


def _write_state(tmp_path: Path, component: str, sha: str, name: str) -> Path:
    output = tmp_path / name
    args = [
        sys.executable,
        str(SCRIPT),
        "write-state",
        "--component",
        component,
        "--sha",
        sha,
        "--output",
        str(output),
    ]
    if component == "api":
        args += ["--digest", DIGEST]
    result = subprocess.run(args, capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr
    return output


def _run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def _select(
    tmp_path: Path,
    repo: Path,
    head: str,
    *,
    api_state: Path,
    demo_state: Path,
    master_sha: str | None = None,
):
    outputs = tmp_path / "github-output"
    summary = tmp_path / "summary.md"
    result = _run(
        [
            "select",
            "--repo-root",
            str(repo),
            "--head",
            head,
            "--master-sha",
            master_sha or head,
            "--api-state",
            str(api_state),
            "--demo-state",
            str(demo_state),
            "--github-output",
            str(outputs),
            "--summary-path",
            str(summary),
        ]
    )
    return result, outputs, summary


def test_write_state_validates_and_records_utc_state(tmp_path):
    output = _write_state(tmp_path, "api", OTHER_SHA, "api.json")
    data = json.loads(output.read_text(encoding="utf-8"))
    assert data["schema"] == 1
    assert data["component"] == "api"
    assert data["sha"] == OTHER_SHA
    assert data["digest"] == DIGEST
    assert data["recorded_at"].endswith("Z")

    demo = _write_state(tmp_path, "demo", OTHER_SHA, "demo.json")
    demo_data = json.loads(demo.read_text(encoding="utf-8"))
    assert demo_data["component"] == "demo"
    assert "digest" not in demo_data

    missing_digest = _run(
        [
            "write-state",
            "--component",
            "api",
            "--sha",
            OTHER_SHA,
            "--output",
            str(tmp_path / "missing.json"),
        ]
    )
    assert missing_digest.returncode == 2
    assert "requires --digest" in missing_digest.stderr

    demo_digest = _run(
        [
            "write-state",
            "--component",
            "demo",
            "--sha",
            OTHER_SHA,
            "--digest",
            DIGEST,
            "--output",
            str(tmp_path / "bad-demo.json"),
        ]
    )
    assert demo_digest.returncode == 2
    assert "takes no --digest" in demo_digest.stderr

    bad_sha = _run(
        [
            "write-state",
            "--component",
            "demo",
            "--sha",
            "abc",
            "--output",
            str(tmp_path / "bad-sha.json"),
        ]
    )
    assert bad_sha.returncode == 2
    assert "40-character" in bad_sha.stderr


def test_frontend_only_changes_select_only_the_demo(tmp_path):
    repo, base = _repo(tmp_path)
    api_state = _write_state(tmp_path, "api", base, "api.json")
    demo_state = _write_state(tmp_path, "demo", base, "demo.json")
    head = _commit(repo, {"demo/src/App.tsx": "export const app = 2;\n"}, "frontend")

    result, outputs, summary = _select(
        tmp_path, repo, head, api_state=api_state, demo_state=demo_state
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["api"] is False
    assert payload["demo"] is True
    assert payload["api_previous_sha"] == base
    assert payload["demo_previous_sha"] == base
    assert "api=false" in outputs.read_text(encoding="utf-8")
    assert "demo=true" in outputs.read_text(encoding="utf-8")
    assert "## Release selection" in summary.read_text(encoding="utf-8")
    assert "Demo range files: demo/src/App.tsx" in summary.read_text(encoding="utf-8")


def test_backend_only_changes_select_only_the_api(tmp_path):
    repo, base = _repo(tmp_path)
    api_state = _write_state(tmp_path, "api", base, "api.json")
    demo_state = _write_state(tmp_path, "demo", base, "demo.json")
    head = _commit(repo, {"app/main.py": "def main(): return 2\n"}, "backend")

    result, outputs, _ = _select(
        tmp_path, repo, head, api_state=api_state, demo_state=demo_state
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["api"] is True
    assert payload["demo"] is False
    assert "api=true" in outputs.read_text(encoding="utf-8")
    assert "demo=false" in outputs.read_text(encoding="utf-8")


def test_combined_changes_select_both_and_multi_commit_range_keeps_pending_work(tmp_path):
    repo, base = _repo(tmp_path)
    api_state = _write_state(tmp_path, "api", base, "api.json")
    demo_state = _write_state(tmp_path, "demo", base, "demo.json")
    _commit(repo, {"demo/src/App.tsx": "export const app = 3;\n"}, "frontend")
    head = _commit(repo, {"app/main.py": "def main(): return 3\n"}, "backend")

    result, _, _ = _select(
        tmp_path, repo, head, api_state=api_state, demo_state=demo_state
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["api"] is True
    assert payload["demo"] is True
    assert set(payload["api_changed_files"]) == {"demo/src/App.tsx", "app/main.py"}
    assert set(payload["demo_changed_files"]) == {"demo/src/App.tsx", "app/main.py"}


def test_docs_only_changes_select_nothing(tmp_path):
    repo, base = _repo(tmp_path)
    api_state = _write_state(tmp_path, "api", base, "api.json")
    demo_state = _write_state(tmp_path, "demo", base, "demo.json")
    head = _commit(
        repo,
        {
            "docs/deployment.md": "# changed docs\n",
            "README.md": "# changed readme\n",
            "openspec/backlog.md": "note\n",
        },
        "docs",
    )

    result, outputs, _ = _select(
        tmp_path, repo, head, api_state=api_state, demo_state=demo_state
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["api"] is False
    assert payload["demo"] is False
    assert "api=false" in outputs.read_text(encoding="utf-8")
    assert "demo=false" in outputs.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "path",
    [
        "app/api/demo/session.py",
        "app/schemas/demo.py",
        "ops/nginx/ai-researcher.conf",
        "ops/release-selection.py",
        ".github/workflows/release.yml",
        "unknown-config.toml",
    ],
)
def test_shared_contract_release_infrastructure_and_unknown_paths_select_both(
    tmp_path, path
):
    repo, base = _repo(tmp_path)
    api_state = _write_state(tmp_path, "api", base, "api.json")
    demo_state = _write_state(tmp_path, "demo", base, "demo.json")
    head = _commit(repo, {path: "changed\n"}, "shared")

    result, _, _ = _select(
        tmp_path, repo, head, api_state=api_state, demo_state=demo_state
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["api"] is True
    assert payload["demo"] is True


def test_identical_state_and_head_selects_nothing(tmp_path):
    repo, base = _repo(tmp_path)
    api_state = _write_state(tmp_path, "api", base, "api.json")
    demo_state = _write_state(tmp_path, "demo", base, "demo.json")

    result, _, _ = _select(
        tmp_path, repo, base, api_state=api_state, demo_state=demo_state
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["api"] is False
    assert payload["demo"] is False


def test_selection_uses_each_components_own_last_deployed_revision(tmp_path):
    repo, base = _repo(tmp_path)
    api_state = _write_state(tmp_path, "api", base, "api.json")
    demo_state = _write_state(tmp_path, "demo", base, "demo.json")
    api_current = _commit(repo, {"app/main.py": "def main(): return 4\n"}, "api deployed")
    api_state = _write_state(tmp_path, "api", api_current, "api2.json")
    head = _commit(repo, {"demo/src/App.tsx": "export const app = 4;\n"}, "demo")

    result, _, _ = _select(
        tmp_path, repo, head, api_state=api_state, demo_state=demo_state
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["api"] is False
    assert payload["demo"] is True
    assert payload["api_previous_sha"] == api_current
    assert payload["demo_previous_sha"] == base


def test_missing_or_malformed_state_fails_closed(tmp_path):
    repo, base = _repo(tmp_path)
    _write_state(tmp_path, "api", base, "api.json")
    demo_state = _write_state(tmp_path, "demo", base, "demo.json")

    missing = _select(
        tmp_path,
        repo,
        base,
        api_state=tmp_path / "missing.json",
        demo_state=demo_state,
    )[0]
    assert missing.returncode == 2
    assert "release state artifact is missing" in missing.stderr

    malformed = tmp_path / "bad.json"
    malformed.write_text("{not-json", encoding="utf-8")
    bad = _select(tmp_path, repo, base, api_state=malformed, demo_state=demo_state)[0]
    assert bad.returncode == 2
    assert "release state is invalid" in bad.stderr

    wrong_component = _write_state(tmp_path, "demo", base, "wrong.json")
    wrong = _select(tmp_path, repo, base, api_state=wrong_component, demo_state=demo_state)[0]
    assert wrong.returncode == 2
    assert "different component" in wrong.stderr


def test_non_ancestor_state_and_stale_head_fail_closed(tmp_path):
    repo, base = _repo(tmp_path)
    api_state = _write_state(tmp_path, "api", base, "api.json")
    demo_state = _write_state(tmp_path, "demo", base, "demo.json")
    _git(repo, "checkout", "-q", "-b", "divergent")
    divergent = _commit(repo, {"app/main.py": "def main(): return 5\n"}, "divergent")
    _git(repo, "checkout", "-q", "-")
    divergent_state = _write_state(tmp_path, "api", divergent, "divergent.json")

    result, _, _ = _select(
        tmp_path,
        repo,
        base,
        api_state=divergent_state,
        demo_state=demo_state,
    )
    assert result.returncode == 2
    assert "is not an ancestor" in result.stderr

    stale, _, _ = _select(
        tmp_path,
        repo,
        base,
        api_state=api_state,
        demo_state=demo_state,
        master_sha=OTHER_SHA,
    )
    assert stale.returncode == 2
    assert "stale release" in stale.stderr


def test_fetch_state_reads_the_latest_non_expired_artifact(tmp_path):
    state_data = {
        "schema": 1,
        "component": "api",
        "sha": OTHER_SHA,
        "digest": DIGEST,
        "recorded_at": "2026-12-26T12:00:00Z",
    }
    archive = BytesIO()
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("api-release-state.json", json.dumps(state_data))
    archive_bytes = archive.getvalue()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            return

        def do_GET(self):
            if self.path.startswith("/repos/abr-ya/ai-researcher-py/actions/artifacts"):
                payload = {
                    "artifacts": [
                        {
                            "id": 2,
                            "name": "release-state-api",
                            "expired": False,
                            "created_at": "2026-12-26T12:01:00Z",
                            "archive_download_url": f"http://127.0.0.1:{self.server.server_port}/archive/2",
                        },
                        {
                            "id": 1,
                            "name": "release-state-api",
                            "expired": False,
                            "created_at": "2026-12-26T11:00:00Z",
                            "archive_download_url": f"http://127.0.0.1:{self.server.server_port}/archive/1",
                        },
                        {
                            "id": 3,
                            "name": "release-state-api",
                            "expired": True,
                            "created_at": "2026-12-26T13:00:00Z",
                            "archive_download_url": f"http://127.0.0.1:{self.server.server_port}/archive/3",
                        },
                        {
                            "id": 4,
                            "name": "other",
                            "expired": False,
                            "created_at": "2026-12-26T14:00:00Z",
                            "archive_download_url": f"http://127.0.0.1:{self.server.server_port}/archive/4",
                        },
                    ]
                }
                body = json.dumps(payload).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path == "/archive/2":
                assert self.headers.get("Authorization") == "Bearer test-token"
                self.send_response(200)
                self.send_header("Content-Length", str(len(archive_bytes)))
                self.end_headers()
                self.wfile.write(archive_bytes)
                return
            if self.path.startswith("/repos/owner/empty/actions/artifacts"):
                body = json.dumps({"artifacts": []}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            self.send_error(404)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        output = tmp_path / "fetched.json"
        base = f"http://127.0.0.1:{server.server_port}"
        result = _run(
            [
                "fetch-state",
                "--repository",
                "abr-ya/ai-researcher-py",
                "--token",
                "test-token",
                "--component",
                "api",
                "--artifact-name",
                "release-state-api",
                "--output",
                str(output),
                "--api-url",
                base,
            ]
        )
        assert result.returncode == 0, result.stderr
        assert json.loads(output.read_text(encoding="utf-8"))["sha"] == OTHER_SHA

        missing = _run(
            [
                "fetch-state",
                "--repository",
                "owner/empty",
                "--token",
                "test-token",
                "--component",
                "api",
                "--artifact-name",
                "release-state-api",
                "--output",
                str(tmp_path / "missing.json"),
                "--api-url",
                base,
            ]
        )
        assert missing.returncode == 2
        assert "no non-expired release state artifact" in missing.stderr
    finally:
        server.shutdown()
        server.server_close()


def test_seed_release_state_workflow_is_manual_secret_free_and_pinned():
    path = ROOT / ".github" / "workflows" / "release-state.yml"
    workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
    triggers = workflow.get("on") or workflow.get(True)
    assert set(triggers) == {"workflow_dispatch"}
    inputs = triggers["workflow_dispatch"]["inputs"]
    assert set(inputs) == {"component", "sha", "digest"}
    assert inputs["component"]["type"] == "choice"
    assert inputs["sha"]["required"] is True
    assert workflow["permissions"] == {}
    job = workflow["jobs"]["seed"]
    assert job["permissions"] == {"contents": "read", "actions": "read"}
    assert "environment" not in job
    assert "secrets." not in path.read_text(encoding="utf-8")
    for step in job["steps"]:
        if "uses" in step:
            _, version = step["uses"].split("@")
            assert version.count(".") == 2
    run = "\n".join(step.get("run", "") for step in job["steps"])
    assert "git merge-base --is-ancestor \"$SHA\" origin/master" in run
    assert "ops/release-selection.py write-state" in run
    assert "--component \"$COMPONENT\" --sha \"$SHA\" --digest \"$DIGEST\"" in run
    upload = next(
        step for step in job["steps"] if step.get("name") == "Upload release state artifact"
    )
    assert upload["uses"] == "actions/upload-artifact@v4.6.2"
    assert upload["with"]["name"] == "release-state-${{ inputs.component }}"
    assert upload["with"]["retention-days"] == 90


def test_manual_release_runbook_documents_selective_state_cleanup_and_retention():
    text = (ROOT / "docs" / "ci-cd" / "react-demo-release.md").read_text(
        encoding="utf-8"
    )
    for needle in (
        "## 7. Automatic selective release (ops-019)",
        "release-state-api",
        "release-state-demo",
        "Seed release state",
        "fails closed",
        "90 days",
        "rollback <full-git-sha>",
        "retention",
        "staging",
    ):
        assert needle in text, needle


def test_fetch_state_does_not_forward_authorization_to_the_signed_redirect_host(tmp_path):
    state_data = {
        "schema": 1,
        "component": "api",
        "sha": OTHER_SHA,
        "digest": DIGEST,
        "recorded_at": "2026-12-26T12:00:00Z",
    }
    archive = BytesIO()
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("api-release-state.json", json.dumps(state_data))
    archive_bytes = archive.getvalue()
    seen_headers: list[str | None] = []

    class SignedHandler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            return

        def do_GET(self):
            seen_headers.append(self.headers.get("Authorization"))
            self.send_response(200)
            self.send_header("Content-Length", str(len(archive_bytes)))
            self.end_headers()
            self.wfile.write(archive_bytes)

    signed = ThreadingHTTPServer(("127.0.0.1", 0), SignedHandler)
    signed_thread = threading.Thread(target=signed.serve_forever, daemon=True)
    signed_thread.start()

    class ApiHandler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            return

        def do_GET(self):
            if self.path.startswith("/repos/abr-ya/ai-researcher-py/actions/artifacts"):
                payload = {
                    "artifacts": [
                        {
                            "id": 9,
                            "name": "release-state-api",
                            "expired": False,
                            "created_at": "2026-12-26T12:01:00Z",
                            "archive_download_url": (
                                f"http://127.0.0.1:{self.server.server_port}/download/9"
                            ),
                        }
                    ]
                }
                body = json.dumps(payload).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path == "/download/9":
                self.send_response(302)
                self.send_header(
                    "Location",
                    f"http://127.0.0.1:{signed.server_port}/signed/artifact.zip",
                )
                self.end_headers()
                return
            self.send_error(404)

    api = ThreadingHTTPServer(("127.0.0.1", 0), ApiHandler)
    api_thread = threading.Thread(target=api.serve_forever, daemon=True)
    api_thread.start()
    try:
        output = tmp_path / "redirected.json"
        result = _run(
            [
                "fetch-state",
                "--repository",
                "abr-ya/ai-researcher-py",
                "--token",
                "test-token",
                "--component",
                "api",
                "--artifact-name",
                "release-state-api",
                "--output",
                str(output),
                "--api-url",
                f"http://127.0.0.1:{api.server_port}",
            ]
        )
        assert result.returncode == 0, result.stderr
        assert json.loads(output.read_text(encoding="utf-8"))["sha"] == OTHER_SHA
        assert seen_headers == [None]
    finally:
        api.shutdown()
        api.server_close()
        signed.shutdown()
        signed.server_close()
