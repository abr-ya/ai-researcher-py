"""Tests of the demo hosting, gateway and publishing contract.

The VPS, Docker and real credentials are unavailable to the test suite, so the Nginx
site file, the publish script, the Compose pass-through and the runbook are checked
directly. The publish script is exercised in a disposable temporary git checkout and
store; the live Nginx container check is `ops/tests/nginx-demo-check.sh`.
"""

import json
import os
import re
import stat
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
NGINX_CONF = ROOT / "ops" / "nginx" / "ai-researcher.conf"
NGINX_CHECK = ROOT / "ops" / "tests" / "nginx-demo-check.sh"
PUBLISH = ROOT / "ops" / "publish-demo.sh"
DEPLOYMENT = ROOT / "docs" / "ci-cd" / "deployment.md"
REACT_RELEASE_DOC = ROOT / "docs" / "ci-cd" / "react-demo-release.md"
README = ROOT / "README.md"
SHA = re.compile(r"^[0-9a-f]{40}$")
MANIFEST_TIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _make_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "demo-check@example.invalid")
    _git(repo, "config", "user.name", "Demo Check")
    (repo / ".gitignore").write_text("demo/dist/\n", encoding="utf-8")
    _git(repo, "add", ".gitignore")
    _git(repo, "commit", "-q", "-m", "initial")
    return repo


def _commit(repo: Path, message: str) -> str:
    (repo / "README.md").write_text(f"{message}\n", encoding="utf-8")
    _git(repo, "add", "README.md")
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


def _build_dist(repo: Path, content: str = "v1") -> None:
    dist = repo / "demo" / "dist"
    assets = dist / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    (dist / "index.html").write_text(
        f'<!doctype html><script src="/demo/assets/app.js"></script><p>{content}</p>\n',
        encoding="utf-8",
    )
    (assets / "app.js").write_text(f'console.log("{content}");\n', encoding="utf-8")


def _run_publish(repo: Path, store: Path, *args: str) -> subprocess.CompletedProcess[str]:
    environment = {
        **os.environ,
        "ROOT": str(repo),
        "DEMO_PUBLISH_DIR": str(store),
        "DEMO_PUBLISH_OWNER": f"{os.getuid()}:{os.getgid()}",
    }
    return subprocess.run(
        ["bash", str(PUBLISH), *args],
        capture_output=True,
        text=True,
        env=environment,
    )


def _build_stage(stage: Path, sha: str, content: str = "v1") -> Path:
    assets = stage / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    (stage / "index.html").write_text(
        f'<!doctype html><script src="/demo/assets/app.js"></script><p>{content}</p>\n',
        encoding="utf-8",
    )
    (assets / "app.js").write_text(f'console.log("{content}");\n', encoding="utf-8")
    (stage / "manifest.json").write_text(
        json.dumps(
            {
                "schema": 1,
                "source_sha": sha,
                "build": {"node_version": "v24.0.0", "npm_version": "11.0.0"},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    return stage


def _run_staged(
    tmp_path: Path, store: Path, stage: Path, lock: Path
) -> subprocess.CompletedProcess[str]:
    environment = {
        **os.environ,
        # Deliberately no checkout exists at this path: staged mode must not touch it.
        "ROOT": str(tmp_path / "no-checkout"),
        "DEMO_PUBLISH_DIR": str(store),
        "DEMO_PUBLISH_OWNER": f"{os.getuid()}:{os.getgid()}",
        "DEMO_HOST_LOCK": str(lock),
    }
    return subprocess.run(
        ["bash", str(PUBLISH), "--staged", str(stage)],
        capture_output=True,
        text=True,
        env=environment,
    )


def test_the_nginx_site_has_public_login_assets_and_a_cookie_gate():
    config = NGINX_CONF.read_text(encoding="utf-8")

    assert "location = /demo/login/ {" in config
    assert "alias /opt/ai-researcher-demo/current/assets/;" in config
    assert "location ^~ /demo/assets/ {" in config
    assert "root /opt/ai-researcher-demo/current;" in config
    assert "absolute_redirect off;" in config
    assert 'if ($cookie_demo_session = "")' in config
    assert config.count('if ($cookie_demo_session = "")') == 2
    assert "return 302 /demo/login/;" in config
    assert "location = /demo/ {" in config
    assert "location = /demo/index.html {" in config
    assert "location = /demo/manifest.json {" in config
    assert "location /demo/ {\n        return 404;\n    }" in config

    for header in (
        "location = /demo/ {",
        "location = /demo/index.html {",
    ):
        start = config.index(header)
        block = config[start : config.index("\n    }", start)]
        assert 'if ($cookie_demo_session = "")' in block
        assert "return 302 /demo/login/;" in block
        assert "root /opt/ai-researcher-demo/current;" in block

    login_start = config.index("location = /demo/login/ {")
    login_block = config[login_start : config.index("\n    }", login_start)]
    assert "if ($cookie_demo_session" not in login_block
    assets_start = config.index("location ^~ /demo/assets/ {")
    assets_block = config[assets_start : config.index("\n    }", assets_start)]
    assert "if ($cookie_demo_session" not in assets_block

    # The served manifest is the public version identity of a release
    # verification: no cookie gate, never cached, straight from the current
    # version directory.
    manifest_start = config.index("location = /demo/manifest.json {")
    manifest_block = config[manifest_start : config.index("\n    }", manifest_start)]
    assert "if ($cookie_demo_session" not in manifest_block
    assert "root /opt/ai-researcher-demo/current;" in manifest_block
    assert "try_files /manifest.json =404;" in manifest_block
    assert 'add_header Cache-Control "no-store" always;' in manifest_block


def test_the_demo_gateway_is_allowlisted_and_injects_the_host_only_key():
    config = NGINX_CONF.read_text(encoding="utf-8")
    match = re.search(r"location /api/demo/ \{(.*?)\n    \}", config, re.S)
    assert match is not None
    gateway = match.group(1)

    assert "proxy_pass http://127.0.0.1:8000;" in gateway
    assert "include /etc/nginx/snippets/ai-researcher-demo-key.conf;" in gateway
    assert "proxy_read_timeout 30s;" in gateway
    assert "proxy_connect_timeout 5s;" in gateway
    for header in (
        "Host $host;",
        "X-Real-IP $remote_addr;",
        "X-Forwarded-For",
        "X-Forwarded-Proto $scheme;",
    ):
        assert header in gateway
    assert "proxy_set_header X-API-Key" not in config
    assert "auth_basic" not in config
    assert "CORS" not in config


def test_the_nginx_check_script_uses_a_stub_snippet_and_never_prints_the_config():
    assert NGINX_CHECK.stat().st_mode & stat.S_IXUSR
    result = subprocess.run(["bash", "-n", str(NGINX_CHECK)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    text = NGINX_CHECK.read_text(encoding="utf-8")
    assert 'FAKE_KEY="stub-upstream-key-not-real"' in text
    assert "proxy_set_header X-API-Key" in text
    assert "/etc/nginx/snippets/ai-researcher-demo-key.conf" in text
    assert "nginx -t" in text
    code = "\n".join(
        line for line in text.splitlines() if not line.lstrip().startswith("#")
    )
    assert "nginx -T" not in code


@pytest.mark.parametrize(
    "path",
    [
        pytest.param(ROOT / "compose.prod.yml", id="production"),
        pytest.param(ROOT / "docker-compose.yml", id="emergency"),
    ],
)
def test_both_compose_files_pass_the_demo_session_secret(path):
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    environment = document["services"]["api"]["environment"]

    assert environment["DEMO_SESSION_SECRET"] == "${DEMO_SESSION_SECRET:-}"


def test_publish_script_is_executable_and_parses():
    assert PUBLISH.stat().st_mode & stat.S_IXUSR

    result = subprocess.run(["bash", "-n", str(PUBLISH)], capture_output=True, text=True)

    assert result.returncode == 0, result.stderr
    script = PUBLISH.read_text(encoding="utf-8")
    assert "docker " not in script
    assert "alembic" not in script
    assert "--rollback" in script


def test_publish_creates_a_versioned_directory_manifest_permissions_and_symlink(tmp_path):
    repo = _make_repo(tmp_path)
    store = tmp_path / "store"
    sha = _git(repo, "rev-parse", "HEAD")
    _build_dist(repo, "published")

    result = _run_publish(repo, store)

    assert result.returncode == 0, result.stderr
    assert sha in result.stdout
    version_dir = store / "versions" / sha
    assert version_dir.is_dir()
    manifest = json.loads((version_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["source_sha"] == sha
    assert MANIFEST_TIME.fullmatch(manifest["published_at"])
    assert "published" in (version_dir / "index.html").read_text(encoding="utf-8")
    assert "published" in (version_dir / "assets" / "app.js").read_text(encoding="utf-8")

    current = store / "current"
    assert current.is_symlink()
    assert os.readlink(current) == f"versions/{sha}"
    assert (current / "index.html").read_text(encoding="utf-8") == (
        version_dir / "index.html"
    ).read_text(encoding="utf-8")
    assert sorted(path.name for path in (store / "versions").iterdir()) == [sha]
    assert not list(set(store.iterdir()) - {store / "versions", current})

    assert stat.S_IMODE(version_dir.stat().st_mode) == 0o755
    assert stat.S_IMODE((version_dir / "assets").stat().st_mode) == 0o755
    files = (
        version_dir / "manifest.json",
        version_dir / "index.html",
        version_dir / "assets" / "app.js",
    )
    for file in files:
        info = file.stat()
        assert stat.S_IMODE(info.st_mode) == 0o644
        assert info.st_uid == os.getuid()
        assert info.st_gid == os.getgid()


def test_publish_refuses_missing_dist_a_dirty_checkout_and_overwriting(tmp_path):
    repo = _make_repo(tmp_path)
    store = tmp_path / "store"

    missing = _run_publish(repo, store)
    assert missing.returncode != 0
    assert "demo/dist is missing" in missing.stderr
    assert not (store / "versions").exists()

    _build_dist(repo, "first")
    ignore = repo / ".gitignore"
    original_ignore = ignore.read_text(encoding="utf-8")
    ignore.write_text(original_ignore + "dirty.txt\n", encoding="utf-8")
    dirty = _run_publish(repo, store)
    assert dirty.returncode != 0
    assert "is not clean" in dirty.stderr
    assert not (store / "versions").exists()
    ignore.write_text(original_ignore, encoding="utf-8")

    published = _run_publish(repo, store)
    assert published.returncode == 0, published.stderr
    sha = _git(repo, "rev-parse", "HEAD")
    version_dir = store / "versions" / sha
    original_manifest = (version_dir / "manifest.json").read_text(encoding="utf-8")

    _build_dist(repo, "second")
    overwrite = _run_publish(repo, store)
    assert overwrite.returncode != 0
    assert "already exists" in overwrite.stderr
    assert "first" in (version_dir / "index.html").read_text(encoding="utf-8")
    assert (version_dir / "manifest.json").read_text(encoding="utf-8") == original_manifest
    assert os.readlink(store / "current") == f"versions/{sha}"


def test_staged_publication_matches_local_layout_without_a_checkout_or_node(tmp_path):
    store = tmp_path / "store"
    lock = tmp_path / "host.lock"
    sha = "a" * 40
    stage = _build_stage(tmp_path / "stage", sha, "staged")

    result = _run_staged(tmp_path, store, stage, lock)

    assert result.returncode == 0, result.stderr
    assert sha in result.stdout
    version_dir = store / "versions" / sha
    manifest = json.loads((version_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["source_sha"] == sha
    assert MANIFEST_TIME.fullmatch(manifest["published_at"])
    assert set(manifest) == {"source_sha", "published_at"}
    assert "staged" in (version_dir / "index.html").read_text(encoding="utf-8")
    assert "staged" in (version_dir / "assets" / "app.js").read_text(encoding="utf-8")
    assert os.readlink(store / "current") == f"versions/{sha}"
    assert not (tmp_path / "no-checkout").exists()
    assert not list((store / "versions").glob(".a*"))

    assert stat.S_IMODE(version_dir.stat().st_mode) == 0o755
    assert stat.S_IMODE((version_dir / "assets").stat().st_mode) == 0o755
    for file in (
        version_dir / "manifest.json",
        version_dir / "index.html",
        version_dir / "assets" / "app.js",
    ):
        info = file.stat()
        assert stat.S_IMODE(info.st_mode) == 0o644
        assert info.st_uid == os.getuid()
        assert info.st_gid == os.getgid()


def test_staged_publication_reuses_identical_content_and_rejects_conflicts(tmp_path):
    store = tmp_path / "store"
    lock = tmp_path / "host.lock"
    sha = "b" * 40
    stage = _build_stage(tmp_path / "stage-a", sha, "first")
    first = _run_staged(tmp_path, store, stage, lock)
    assert first.returncode == 0, first.stderr
    version_dir = store / "versions" / sha
    original_manifest = (version_dir / "manifest.json").read_text(encoding="utf-8")

    reused = _run_staged(tmp_path, store, stage, lock)
    assert reused.returncode == 0, reused.stderr
    assert "reused" in reused.stdout
    assert (version_dir / "manifest.json").read_text(encoding="utf-8") == original_manifest
    assert os.readlink(store / "current") == f"versions/{sha}"
    assert [path.name for path in (store / "versions").iterdir()] == [sha]

    conflicting = _build_stage(tmp_path / "stage-b", sha, "second")
    rejected = _run_staged(tmp_path, store, conflicting, lock)
    assert rejected.returncode != 0
    assert "different content" in rejected.stderr
    assert "first" in (version_dir / "index.html").read_text(encoding="utf-8")
    assert (version_dir / "manifest.json").read_text(encoding="utf-8") == original_manifest
    assert os.readlink(store / "current") == f"versions/{sha}"


def test_staged_publication_keeps_previous_version_for_rollback(tmp_path):
    store = tmp_path / "store"
    lock = tmp_path / "host.lock"
    sha1 = "c" * 40
    sha2 = "d" * 40
    stage1 = _build_stage(tmp_path / "stage-1", sha1, "v1")
    stage2 = _build_stage(tmp_path / "stage-2", sha2, "v2")
    assert _run_staged(tmp_path, store, stage1, lock).returncode == 0
    assert _run_staged(tmp_path, store, stage2, lock).returncode == 0
    assert os.readlink(store / "current") == f"versions/{sha2}"

    rollback = _run_publish(tmp_path / "unused", store, "--rollback", sha1)

    assert rollback.returncode == 0, rollback.stderr
    assert os.readlink(store / "current") == f"versions/{sha1}"
    assert (store / "versions" / sha2 / "index.html").is_file()
    assert "v1" in (store / "current" / "index.html").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda stage: (stage / "manifest.json").unlink(), "manifest.json"),
        (
            lambda stage: (stage / "manifest.json").write_text(
                json.dumps({"build": {"node_version": "v24"}}),
                encoding="utf-8",
            ),
            "source_sha",
        ),
        (lambda stage: (stage / "index.html").unlink(), "index.html"),
        (
            lambda stage: (stage / "manifest.json").write_text(
                json.dumps({"source_sha": "e" * 40}), encoding="utf-8"
            ),
            "build metadata",
        ),
    ],
)
def test_staged_publication_refuses_unverified_staging(tmp_path, mutate, message):
    store = tmp_path / "store"
    lock = tmp_path / "host.lock"
    stage = _build_stage(tmp_path / "stage", "e" * 40, "bad")
    mutate(stage)

    result = _run_staged(tmp_path, store, stage, lock)

    assert result.returncode != 0
    assert message in result.stderr
    assert not (store / "versions" / ("e" * 40)).exists()
    assert not (store / "current").exists()


@pytest.mark.skipif(sys.platform != "linux", reason="flock is a Linux host check")
def test_staged_publication_refuses_while_the_host_lock_is_held(tmp_path):
    import fcntl

    store = tmp_path / "store"
    store.mkdir()
    lock = store / "host.lock"
    sha = "f" * 40
    stage = _build_stage(tmp_path / "stage", sha, "locked")
    with lock.open("w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = _run_staged(tmp_path, store, stage, lock)

    assert result.returncode != 0
    assert "another host release holds" in result.stderr
    assert not (store / "versions" / sha).exists()
    assert not (store / "current").exists()


def test_rollback_switches_current_without_touching_published_versions(tmp_path):
    repo = _make_repo(tmp_path)
    store = tmp_path / "store"
    _build_dist(repo, "v1")
    sha1 = _git(repo, "rev-parse", "HEAD")
    assert _run_publish(repo, store).returncode == 0

    sha2 = _commit(repo, "second release")
    assert sha1 != sha2
    _build_dist(repo, "v2")
    second = _run_publish(repo, store)
    assert second.returncode == 0, second.stderr
    assert os.readlink(store / "current") == f"versions/{sha2}"

    rollback = _run_publish(repo, store, "--rollback", sha1)

    assert rollback.returncode == 0, rollback.stderr
    assert os.readlink(store / "current") == f"versions/{sha1}"
    assert "v1" in (store / "current" / "index.html").read_text(encoding="utf-8")
    assert "v2" in (store / "versions" / sha2 / "index.html").read_text(encoding="utf-8")
    assert manifest_sha(store / "versions" / sha1) == sha1
    assert manifest_sha(store / "versions" / sha2) == sha2


def manifest_sha(version_dir: Path) -> str:
    return json.loads((version_dir / "manifest.json").read_text(encoding="utf-8"))[
        "source_sha"
    ]


def test_rollback_rejects_bad_arguments_and_unknown_versions(tmp_path):
    repo = _make_repo(tmp_path)
    store = tmp_path / "store"
    _build_dist(repo, "v1")
    assert _run_publish(repo, store).returncode == 0
    sha = _git(repo, "rev-parse", "HEAD")

    short = _run_publish(repo, store, "--rollback", "abc")
    assert short.returncode != 0
    assert "40-character" in short.stderr

    unknown = _run_publish(repo, store, "--rollback", "b" * 40)
    assert unknown.returncode != 0
    assert "is not published" in unknown.stderr

    missing = _run_publish(repo, store, "--rollback")
    assert missing.returncode != 0
    assert "usage:" in missing.stderr

    assert os.readlink(store / "current") == f"versions/{sha}"


def test_the_runbook_documents_the_hosting_and_tester_procedure():
    text = DEPLOYMENT.read_text(encoding="utf-8")
    for needle in (
        "## 7a. Demo tester access and hosting",
        "DEMO_SESSION_SECRET",
        "/etc/nginx/snippets/ai-researcher-demo-key.conf",
        "proxy_set_header X-API-Key",
        "ops/publish-demo.sh",
        "--rollback",
        "ops/demo-testers.sh add",
        "nginx -T",
        "alembic upgrade head",
        "302 /demo/login/",
        "proxy_read_timeout 30s",
        "docs/ci-cd/react-demo-release.md",
    ):
        assert needle in text, needle
    assert "/opt/ai-researcher-demo/versions/<sha>/" in text
    assert "manifest.json" in text
    assert "Never run `sudo nginx -T`" in text
    assert "demo_access_key" not in text


def test_the_react_demo_release_runbook_documents_the_manual_release():
    text = REACT_RELEASE_DOC.read_text(encoding="utf-8")
    for needle in (
        "## 1. Operator prerequisites",
        "## 2. The `react-production` GitHub Environment",
        "## 3. Running a release",
        "## 4. Verification and rollback",
        "## 5. Staging cleanup and retention",
        "install -o root -g root -m 0755 ops/react-production-trigger.sh",
        "/usr/local/lib/ai-researcher-react-artifact.py",
        "sudo rm -f /usr/local/lib/ai-researcher-demo-artifact.py",
        "install -o root -g root -m 0755 ops/publish-demo.sh",
        "/usr/local/sbin/ai-researcher-publish-demo",
        "DEPLOY_SSH_KEY",
        "DEPLOY_KNOWN_HOSTS",
        "DEPLOY_HOST",
        "DEPLOY_USER",
        "DEPLOY_BASE_URL",
        "github-react-production",
        "ops/publish-demo.sh --rollback <full-40-character-git-sha>",
        "/opt/ai-researcher-demo/.staging",
        "at least the one before it",
        "deployment.md` §7a",
    ):
        assert needle in text, needle


def test_the_readme_documents_the_local_demo_client_checks_and_routes():
    text = README.read_text(encoding="utf-8")
    for needle in (
        "## Demo client (Math Tutor)",
        "demo/README.md",
        "npm ci",
        "npm test",
        "npm run build",
        "/demo/login/",
        "/api/demo/v1/session",
        "DEMO_SESSION_SECRET",
        "demo_testers",
    ):
        assert needle in text, needle
    assert "real credentials" not in text.lower()
