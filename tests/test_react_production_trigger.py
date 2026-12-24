"""Parsing and dispatch checks for the restricted react-production trigger."""

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TRIGGER = ROOT / "ops" / "react-production-trigger.sh"
TRIGGER_TEXT = TRIGGER.read_text(encoding="utf-8")

SHA = "a" * 40
CHECKSUM = "b" * 64
SIZE = "12345"


def _run(args: list[str], env: dict[str, str] | None = None):
    full_env = os.environ.copy()
    full_env.pop("SSH_ORIGINAL_COMMAND", None)
    full_env.update(env or {})
    return subprocess.run(
        args,
        cwd=ROOT,
        env=full_env,
        text=True,
        capture_output=True,
        check=False,
        timeout=30,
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
    home = tmp_path / "home"
    home.mkdir()
    return script, log, home


def _forced(fake_runuser, command: str | None, *args: str):
    runuser, log, home = fake_runuser
    env = {
        "TRIGGER_RUNUSER": str(runuser),
        "TRIGGER_DEPLOY_HOME": str(home),
        "FAKE_RUNUSER_LOG": str(log),
    }
    if command is not None:
        env["SSH_ORIGINAL_COMMAND"] = command
    return _run(["bash", str(TRIGGER), *args], env=env)


def test_the_forced_command_reaches_deploy_with_validated_values(fake_runuser):
    result = _forced(fake_runuser, f"{SHA} {CHECKSUM} {SIZE}")

    assert result.returncode == 0, result.stderr
    _, log, home = fake_runuser
    args = log.read_text(encoding="utf-8").splitlines()
    assert args[:3] == ["-u", "deploy", "--"]
    assert args[3] == "/usr/bin/env"
    assert "-i" in args
    assert f"HOME={home}" in args
    assert "USER=deploy" in args
    assert "PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" in args
    stage_index = args.index("--stage")
    assert args[stage_index + 1 :] == [SHA, CHECKSUM, SIZE]


def test_the_forced_command_requires_the_request_environment(fake_runuser):
    result = _forced(fake_runuser, None)

    assert result.returncode != 0
    assert "refused" in result.stderr
    assert not fake_runuser[1].exists()


@pytest.mark.parametrize(
    "command",
    [
        "",
        "   ",
        f"{SHA} {CHECKSUM}",
        f"{SHA} {CHECKSUM} {SIZE} extra",
        f" {SHA} {CHECKSUM} {SIZE}",
        f"{SHA} {CHECKSUM} {SIZE} ",
        f"{SHA} {CHECKSUM} {SIZE}\n",
        f"{SHA}\t{CHECKSUM}\t{SIZE}",
        f"{SHA.upper()} {CHECKSUM} {SIZE}",
        f"{'a' * 39} {CHECKSUM} {SIZE}",
        f"{'a' * 41} {CHECKSUM} {SIZE}",
        f"{SHA} {'b' * 63} {SIZE}",
        f"{SHA} {'b' * 65} {SIZE}",
        f"{SHA} {CHECKSUM.upper()} {SIZE}",
        f"{SHA} {CHECKSUM} 0",
        f"{SHA} {CHECKSUM} 0123",
        f"{SHA} {CHECKSUM} -1",
        f"{SHA} {CHECKSUM} 12abc",
        f"{SHA} {CHECKSUM} 33554433",
        f"{SHA}; id {CHECKSUM} {SIZE}",
        f"$(id) {CHECKSUM} {SIZE}",
        f"`id` {CHECKSUM} {SIZE}",
        f"{SHA} {CHECKSUM} {SIZE} | sh",
        f"{SHA} {CHECKSUM} {SIZE} && true",
        f"/tmp/archive {SHA} {CHECKSUM} {SIZE}",
        f"--stage {SHA} {CHECKSUM} {SIZE}",
        "git status",
        "docker ps",
    ],
)
def test_the_forced_command_rejects_invalid_or_foreign_requests(
    command, fake_runuser
):
    result = _forced(fake_runuser, command)

    assert result.returncode != 0
    assert "react-production-trigger: refused" in result.stderr
    assert not fake_runuser[1].exists()


def test_the_forced_command_accepts_no_extra_process_arguments(fake_runuser):
    result = _forced(fake_runuser, f"{SHA} {CHECKSUM} {SIZE}", "unexpected")

    assert result.returncode != 0
    assert not fake_runuser[1].exists()


def test_stage_mode_dispatches_to_the_verified_artifact_helper(tmp_path):
    repo = tmp_path / "repo"
    helper = repo / "ops" / "react-artifact.py"
    helper.parent.mkdir(parents=True)
    helper.write_text("# placeholder\n", encoding="utf-8")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "python.log"
    python = bin_dir / "python3"
    python.write_text(
        '#!/usr/bin/env bash\nprintf \'%s\\n\' "$@" > "$FAKE_PYTHON_LOG"\n'
        "cat >/dev/null\n",
        encoding="utf-8",
    )
    python.chmod(0o755)
    store = tmp_path / "store"
    env = {
        **os.environ,
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "REACT_DELIVERY_HELPER": str(helper),
        "REACT_DELIVERY_STORE": str(store),
        "FAKE_PYTHON_LOG": str(log),
    }
    result = subprocess.run(
        ["bash", str(TRIGGER), "--stage", SHA, CHECKSUM, SIZE],
        cwd=ROOT,
        env=env,
        input=b"archive-bytes",
        capture_output=True,
        check=False,
        timeout=30,
    )

    assert result.returncode == 0, result.stderr.decode()
    args = log.read_text(encoding="utf-8").splitlines()
    assert Path(args[0]).resolve() == helper.resolve()
    assert args[1] == "stage"
    assert "--store" in args
    assert Path(args[args.index("--store") + 1]).resolve() == store.resolve()
    assert args[args.index("--sha") + 1] == SHA
    assert args[args.index("--checksum") + 1] == CHECKSUM
    assert args[args.index("--bytes") + 1] == SIZE


@pytest.mark.parametrize(
    "arguments",
    [
        [SHA, CHECKSUM],
        [SHA, CHECKSUM, SIZE, "extra"],
        ["abc", CHECKSUM, SIZE],
        [SHA.upper(), CHECKSUM, SIZE],
        [SHA, "b" * 63, SIZE],
        [SHA, CHECKSUM, "0"],
        [SHA, CHECKSUM, "33554433"],
        [SHA, CHECKSUM, "12abc"],
    ],
)
def test_stage_mode_rejects_malformed_arguments_before_calling_python(
    arguments, tmp_path
):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "python.log"
    python = bin_dir / "python3"
    python.write_text(
        "#!/usr/bin/env bash\nprintf called > \"$FAKE_PYTHON_LOG\"\n",
        encoding="utf-8",
    )
    python.chmod(0o755)
    env = {
        **os.environ,
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "REACT_DELIVERY_HELPER": str(tmp_path / "helper.py"),
        "REACT_DELIVERY_STORE": str(tmp_path / "store"),
        "FAKE_PYTHON_LOG": str(log),
    }
    result = subprocess.run(
        ["bash", str(TRIGGER), "--stage", *arguments],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        check=False,
        timeout=30,
    )

    assert result.returncode != 0
    assert not log.exists()


def test_the_delivery_trigger_is_separate_from_the_api_release_credential():
    assert "github-deploy" not in TRIGGER_TEXT
    assert "ai-researcher-release-trigger" not in TRIGGER_TEXT
    assert "eval " not in TRIGGER_TEXT
    assert "sh -c" not in TRIGGER_TEXT
