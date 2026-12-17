"""Behavior and contract checks for the restricted release trigger (ops-011).

The parser tests drive the forced-command mode with a fake `runuser`, so rejected requests
never leave the process. The apply tests use a real disposable git remote and checkout with
a stand-in `ops/deploy.sh`; nothing real is deployed or built.
"""

import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
TRIGGER = ROOT / "ops" / "release-trigger.sh"
TRIGGER_TEXT = TRIGGER.read_text(encoding="utf-8")
DEPLOYMENT_DOC = (ROOT / "docs" / "ci-cd" / "deployment.md").read_text(encoding="utf-8")

SHA = "a" * 40
OTHER_SHA = "b" * 40
DIGEST = "ghcr.io/abr-ya/ai-researcher-py@sha256:" + "c" * 64

FAKE_DEPLOY = """#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [ "$#" -ne 1 ]; then
  printf 'unexpected-args=%s\\n' "$*" > "$ROOT/fake-deploy.txt"
  exit 9
fi
if ( exec 8>"$ROOT/.deploy/lock"; flock -n 8 ) 2>/dev/null; then
  lock_state=unlocked
else
  lock_state=held
fi
{
  printf 'args=%s\\n' "$#"
  printf 'digest=%s\\n' "$1"
  printf 'lock=%s\\n' "$lock_state"
  printf 'handoff=%s\\n' "${DEPLOY_LOCK_HELD:-}"
  printf 'expected=%s\\n' "${DEPLOY_EXPECTED_SHA:-}"
} > "$ROOT/fake-deploy.txt"
"""


def _run(args, env=None, cwd=ROOT):
    full_env = os.environ.copy()
    full_env.pop("SSH_ORIGINAL_COMMAND", None)
    full_env.update(env or {})
    return subprocess.run(
        args,
        cwd=cwd,
        env=full_env,
        text=True,
        capture_output=True,
        check=False,
        timeout=60,
    )


@pytest.fixture
def fake_runuser(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "runuser.log"
    script = bin_dir / "runuser"
    script.write_text(
        '#!/usr/bin/env bash\nprintf \'%s\\n\' "$@" > "$FAKE_RUNUSER_LOG"\n',
        encoding="utf-8",
    )
    script.chmod(0o755)
    return script, log


def _forced(fake_runuser, home: Path, command: str | None, *args: str):
    runuser, log = fake_runuser
    env = {
        "TRIGGER_RUNUSER": str(runuser),
        "TRIGGER_DEPLOY_HOME": str(home),
        "FAKE_RUNUSER_LOG": str(log),
    }
    if command is not None:
        env["SSH_ORIGINAL_COMMAND"] = command
    return _run(["bash", str(TRIGGER), *args], env=env)


def test_unit_the_forced_command_reaches_deploy_with_the_validated_values(fake_runuser, tmp_path):
    result = _forced(fake_runuser, tmp_path, f"{SHA} {DIGEST}")

    assert result.returncode == 0, result.stderr
    runuser, log = fake_runuser
    args = log.read_text(encoding="utf-8").splitlines()
    assert args[:3] == ["-u", "deploy", "--"]
    assert args[3] == "/usr/bin/env"
    assert "-i" in args
    assert "HOME=" + str(tmp_path) in args
    assert "PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" in args
    apply_index = args.index("--apply")
    assert args[apply_index + 1 :] == [SHA, DIGEST]


def test_unit_the_forced_command_requires_the_request_environment(fake_runuser, tmp_path):
    result = _forced(fake_runuser, tmp_path, None)

    assert result.returncode != 0
    assert "refused" in result.stderr
    assert not fake_runuser[1].exists()


@pytest.mark.parametrize(
    "command",
    [
        "",
        "   ",
        f"{SHA}",
        f"{SHA} {DIGEST} extra",
        f"{SHA}  {DIGEST}",
        f" {SHA} {DIGEST}",
        f"{SHA} {DIGEST} ",
        f"{SHA} {DIGEST}\n",
        f"{SHA}\t{DIGEST}",
        f"{SHA.upper()} {DIGEST}",
        f"{'a' * 39} {DIGEST}",
        f"{'a' * 41} {DIGEST}",
        f"{SHA} {DIGEST.replace('abr-ya', 'someone-else')}",
        f"{SHA} {DIGEST.replace('@sha256:', ':')}",
        f"{SHA} {DIGEST.replace('sha256:', 'sha256:0')}",
        f"{SHA}; id {DIGEST}",
        f"$(id) {DIGEST}",
        f"`id` {DIGEST}",
        f"{SHA} {DIGEST} | sh",
        f"{SHA} {DIGEST} && true",
        "git status",
        "docker ps",
        f"--apply {SHA} {DIGEST}",
    ],
)
def test_unit_the_forced_command_rejects_invalid_or_foreign_requests(
    command, fake_runuser, tmp_path
):
    result = _forced(fake_runuser, tmp_path, command)

    assert result.returncode != 0
    assert "release-trigger: refused" in result.stderr
    assert not fake_runuser[1].exists()


def test_unit_the_forced_command_accepts_no_extra_process_arguments(fake_runuser, tmp_path):
    result = _forced(fake_runuser, tmp_path, f"{SHA} {DIGEST}", "unexpected")

    assert result.returncode != 0
    assert not fake_runuser[1].exists()


def _git(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.update(
        {
            "GIT_AUTHOR_NAME": "Release Trigger Test",
            "GIT_AUTHOR_EMAIL": "trigger-test@example.com",
            "GIT_COMMITTER_NAME": "Release Trigger Test",
            "GIT_COMMITTER_EMAIL": "trigger-test@example.com",
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
        }
    )
    return subprocess.run(
        [
            "git",
            "-c",
            "commit.gpgsign=false",
            "-c",
            "init.defaultBranch=master",
            *args,
        ],
        cwd=cwd,
        env=env,
        text=True,
        capture_output=True,
        check=True,
        timeout=60,
    )


def _new_repository(tmp_path: Path) -> SimpleNamespace:
    remote = tmp_path / "remote.git"
    _git("init", "--bare", "--initial-branch=master", str(remote), cwd=tmp_path)
    seed = tmp_path / "seed"
    seed.mkdir()
    _git("init", "--initial-branch=master", cwd=seed)
    ops = seed / "ops"
    ops.mkdir()
    deploy = ops / "deploy.sh"
    deploy.write_text(FAKE_DEPLOY, encoding="utf-8")
    deploy.chmod(0o755)
    (seed / ".gitignore").write_text(
        ".deploy/\nops/smoke-report-*.txt\n", encoding="utf-8"
    )
    (seed / "README.md").write_text("first\n", encoding="utf-8")
    _git("add", ".", cwd=seed)
    _git("commit", "-m", "first", cwd=seed)
    first = _git("rev-parse", "HEAD", cwd=seed).stdout.strip()
    _git("push", str(remote), "master:master", cwd=seed)

    checkout = tmp_path / "checkout"
    _git("clone", str(remote), str(checkout), cwd=tmp_path)
    return SimpleNamespace(
        remote=remote, seed=seed, checkout=checkout, first=first
    )


def _push_second(repository: SimpleNamespace) -> str:
    (repository.seed / "README.md").write_text("second\n", encoding="utf-8")
    _git("add", "README.md", cwd=repository.seed)
    _git("commit", "-m", "second", cwd=repository.seed)
    second = _git("rev-parse", "HEAD", cwd=repository.seed).stdout.strip()
    _git("push", str(repository.remote), "master:master", cwd=repository.seed)
    return second


def _apply(repository: SimpleNamespace, *args: str):
    env = {
        "DEPLOY_ROOT": str(repository.checkout),
        "DEPLOY_STATE_DIR": str(repository.checkout / ".deploy"),
    }
    return _run(["bash", str(TRIGGER), "--apply", *args], env=env)


def _head(checkout: Path) -> str:
    return _git("rev-parse", "HEAD", cwd=checkout).stdout.strip()


def _fake_deploy_result(checkout: Path) -> dict[str, str]:
    path = checkout / "fake-deploy.txt"
    if not path.exists():
        return {}
    return dict(
        line.split("=", 1)
        for line in path.read_text(encoding="utf-8").splitlines()
        if "=" in line
    )


def test_the_trigger_fast_forwards_the_checkout_and_hands_over_the_lock(tmp_path):
    repository = _new_repository(tmp_path)
    second = _push_second(repository)
    (repository.checkout / "ops" / "smoke-report-20261217-000000.txt").write_text(
        "ignored report\n", encoding="utf-8"
    )

    result = _apply(repository, second, DIGEST)

    assert result.returncode == 0, result.stderr
    assert _head(repository.checkout) == second
    recorded = _fake_deploy_result(repository.checkout)
    assert recorded["args"] == "1"
    assert recorded["digest"] == DIGEST
    assert recorded["lock"] == "held"
    assert recorded["handoff"] == "1"
    assert recorded["expected"] == second


def test_the_trigger_rejects_a_stale_request_before_touching_the_checkout(tmp_path):
    repository = _new_repository(tmp_path)
    _push_second(repository)

    result = _apply(repository, repository.first, DIGEST)

    assert result.returncode != 0
    assert "stale request" in result.stderr
    assert _head(repository.checkout) == repository.first
    assert not (repository.checkout / "fake-deploy.txt").exists()


def test_the_trigger_rejects_an_unknown_commit_before_touching_the_checkout(tmp_path):
    repository = _new_repository(tmp_path)

    result = _apply(repository, "f" * 40, DIGEST)

    assert result.returncode != 0
    assert "stale request" in result.stderr
    assert _head(repository.checkout) == repository.first
    assert not (repository.checkout / "fake-deploy.txt").exists()


@pytest.mark.parametrize(
    "args",
    [
        ("a" * 39, DIGEST),
        (SHA, DIGEST.replace("abr-ya", "someone-else")),
        (SHA, DIGEST.replace("@sha256:", ":")),
        (SHA, DIGEST + "0"),
        (SHA, DIGEST, "extra"),
    ],
)
def test_the_trigger_rejects_malformed_arguments_without_touching_git(tmp_path, args):
    repository = _new_repository(tmp_path)

    result = _apply(repository, *args)

    assert result.returncode != 0
    assert _head(repository.checkout) == repository.first
    assert not (repository.checkout / "fake-deploy.txt").exists()


def test_the_trigger_refuses_a_dirty_checkout(tmp_path):
    repository = _new_repository(tmp_path)
    second = _push_second(repository)
    (repository.checkout / "README.md").write_text("dirty\n", encoding="utf-8")

    result = _apply(repository, second, DIGEST)

    assert result.returncode != 0
    assert "not clean" in result.stderr
    assert _head(repository.checkout) == repository.first
    assert not (repository.checkout / "fake-deploy.txt").exists()


def test_the_trigger_refuses_a_non_fast_forward_checkout(tmp_path):
    repository = _new_repository(tmp_path)
    second = _push_second(repository)
    (repository.checkout / "local.txt").write_text("local\n", encoding="utf-8")
    _git("add", "local.txt", cwd=repository.checkout)
    _git("commit", "-m", "local", cwd=repository.checkout)
    local_head = _head(repository.checkout)

    result = _apply(repository, second, DIGEST)

    assert result.returncode != 0
    assert "fast-forward" in result.stderr
    assert _head(repository.checkout) == local_head
    assert not (repository.checkout / "fake-deploy.txt").exists()


def test_the_trigger_refuses_when_the_remote_master_cannot_be_read(tmp_path):
    repository = _new_repository(tmp_path)
    _git("remote", "set-url", "origin", str(tmp_path / "missing.git"), cwd=repository.checkout)

    result = _apply(repository, repository.first, DIGEST)

    assert result.returncode != 0
    assert "nothing was changed" in result.stderr
    assert _head(repository.checkout) == repository.first
    assert not (repository.checkout / "fake-deploy.txt").exists()


@pytest.mark.skipif(sys.platform != "linux", reason="flock is a Linux host check")
def test_the_trigger_refuses_while_another_release_holds_the_lock(tmp_path):
    import fcntl

    repository = _new_repository(tmp_path)
    second = _push_second(repository)
    state = repository.checkout / ".deploy"
    state.mkdir()
    with (state / "lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = _apply(repository, second, DIGEST)

    assert result.returncode != 0
    assert "another release holds" in result.stderr
    assert _head(repository.checkout) == repository.first
    assert not (repository.checkout / "fake-deploy.txt").exists()


def test_smoke_reports_are_ignored_by_the_repository():
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "ops/smoke-report-*.txt" in gitignore


def test_the_trigger_installation_contract_is_documented():
    assert (
        'restrict,command="/usr/bin/sudo -n /usr/local/sbin/ai-researcher-release-trigger"'
        in DEPLOYMENT_DOC
    )
    assert 'Defaults:github-deploy env_keep += "SSH_ORIGINAL_COMMAND"' in DEPLOYMENT_DOC
    assert (
        "github-deploy ALL=(root) NOPASSWD: /usr/local/sbin/ai-researcher-release-trigger"
        in DEPLOYMENT_DOC
    )
    assert "install -o root -g root -m 0755" in DEPLOYMENT_DOC
    assert "ops/release-trigger.sh" in DEPLOYMENT_DOC


def test_the_trigger_never_evaluates_request_text():
    assert "eval " not in TRIGGER_TEXT
    assert "sh -c" not in TRIGGER_TEXT
    assert "--rollback-compatible" not in TRIGGER_TEXT.replace(
        "The automatic path never passes --rollback-compatible.", ""
    )
