"""Small behavioral checks for the guarded release without Docker or Neon."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "ops" / "deploy.sh"
DIGEST = "ghcr.io/abr-ya/ai-researcher-py@sha256:" + "a" * 64
SOURCE_ID = "sha256:" + "1" * 64
TARGET_ID = "sha256:" + "2" * 64
SOURCE_REF = "ai-researcher:0.1.0"
HEAD = "20261210_0001"

FAKE_DOCKER = """#!/usr/bin/env python3
import os
import sys
from pathlib import Path

args = sys.argv[1:]
root = Path(os.environ["FAKE_DOCKER_ROOT"])
with (root / "calls").open("a") as stream:
    stream.write(" ".join(args) + "\\n")

if args[0] == "info":
    sys.exit(0)
if args[0] == "pull":
    sys.exit(1 if os.environ.get("FAKE_PULL_FAIL") == "1" else 0)
if args[0] == "images":
    sys.exit(0)
if args[0] == "ps":
    sys.exit(0)
if args[0] == "image" and args[1] == "inspect":
    if "--format" in args:
        fmt = args[args.index("--format") + 1]
        if "revision" in fmt:
            print(os.environ.get("FAKE_IMAGE_REVISION", ""))
        else:
            print(os.environ["FAKE_TARGET_ID"])
    sys.exit(0)
if args[0] == "inspect":
    fmt = args[args.index("--format") + 1]
    if fmt == "{{.Image}}":
        print((root / "running_id").read_text())
    elif fmt == "{{.Config.Image}}":
        print((root / "running_ref").read_text())
    else:
        print("healthy")
    sys.exit(0)
if args[0] == "compose":
    if "ps" in args:
        print("fake-container")
        sys.exit(0)
    if "run" in args:
        if args[-1] == "current":
            print((root / "revision").read_text().strip())
        elif args[-1] == "heads":
            print(os.environ["FAKE_HEAD"])
        elif args[-2:] == ["upgrade", "head"]:
            if os.environ.get("FAKE_UPGRADE_FAIL") == "1":
                sys.exit(1)
            (root / "revision").write_text(os.environ["FAKE_HEAD"])
        sys.exit(0)
    if "up" in args:
        compose_file = args[args.index("-f") + 1]
        if (
            Path(compose_file).name == "docker-compose.yml"
            and os.environ.get("FAKE_ROLLBACK_FAIL") == "1"
        ):
            sys.exit(1)
        if Path(compose_file).name == "compose.prod.yml":
            (root / "running_id").write_text(os.environ["FAKE_TARGET_ID"])
            (root / "running_ref").write_text(os.environ["FAKE_DIGEST"])
        else:
            (root / "running_id").write_text(os.environ["FAKE_SOURCE_ID"])
            (root / "running_ref").write_text("ai-researcher:0.1.0")
        sys.exit(0)
sys.exit(2)
"""


@pytest.fixture
def fake_release(tmp_path: Path) -> tuple[dict[str, str], Path]:
    fake_root = tmp_path / "docker"
    fake_root.mkdir()
    (fake_root / "running_id").write_text(SOURCE_ID)
    (fake_root / "running_ref").write_text(SOURCE_REF)
    (fake_root / "revision").write_text(HEAD)

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    docker = bin_dir / "docker"
    docker.write_text(FAKE_DOCKER)
    docker.chmod(0o755)
    curl = bin_dir / "curl"
    curl.write_text(
        "#!/bin/sh\n"
        'if [ "${FAKE_CANDIDATE_UNREADY:-0}" = 1 ] && '
        '[ "$(cat "$FAKE_DOCKER_ROOT/running_id")" = "$FAKE_TARGET_ID" ]; then\n'
        "  exit 1\n"
        "fi\n"
        "exit 0\n"
    )
    curl.chmod(0o755)
    timeout = bin_dir / "timeout"
    timeout.write_text("#!/bin/sh\nexit ${FAKE_SMOKE_FAIL:-0}\n")
    timeout.chmod(0o755)

    env = os.environ.copy()
    env.update(
        {
            "PATH": f"{bin_dir}:{env['PATH']}",
            "FAKE_DOCKER_ROOT": str(fake_root),
            "FAKE_DIGEST": DIGEST,
            "FAKE_TARGET_ID": TARGET_ID,
            "FAKE_SOURCE_ID": SOURCE_ID,
            "FAKE_HEAD": HEAD,
            "DEPLOY_STATE_DIR": str(tmp_path / "state"),
            "DEPLOY_MIN_FREE_MB": "1",
            "DEPLOY_HEALTH_WAIT": "1",
            "DEPLOY_PROJECT": "ops009-fake",
            "DATABASE_URL": "postgresql+psycopg://unused:unused@127.0.0.1/unused",
            "API_KEY": "fake-key",
        }
    )
    return env, fake_root


def run_release(env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(SCRIPT), *args],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        check=False,
        timeout=30,
    )


def calls(fake_root: Path) -> str:
    return (fake_root / "calls").read_text()


def test_first_transition_refuses_schema_change_without_proof(fake_release):
    env, fake_root = fake_release
    (fake_root / "revision").write_text("older")
    result = run_release(env, DIGEST)

    assert result.returncode != 0
    assert "--rollback-compatible" in result.stderr
    assert (fake_root / "running_id").read_text() == SOURCE_ID
    assert "alembic upgrade head" not in calls(fake_root)
    assert " up " not in calls(fake_root)


def test_matching_revision_skips_upgrade_and_releases(fake_release):
    env, fake_root = fake_release
    result = run_release(env, DIGEST)

    assert result.returncode == 0, result.stderr
    assert "alembic upgrade head" not in calls(fake_root)
    assert (fake_root / "running_id").read_text() == TARGET_ID
    log = Path(env["DEPLOY_STATE_DIR"]) / "deploy-log.jsonl"
    assert json.loads(log.read_text().splitlines()[-1])["migration_result"] == "already-at-head"


def test_first_transition_restores_source_after_same_schema_failure(fake_release):
    env, fake_root = fake_release
    env["FAKE_CANDIDATE_UNREADY"] = "1"
    result = run_release(env, DIGEST)

    assert result.returncode != 0
    assert (fake_root / "running_id").read_text() == SOURCE_ID
    log = Path(env["DEPLOY_STATE_DIR"]) / "deploy-log.jsonl"
    failure = json.loads(log.read_text().splitlines()[-1])
    assert failure["result"] == "failed"
    assert failure["rollback"] == "restored"


def test_proven_schema_change_runs_migration_before_switch(fake_release):
    env, fake_root = fake_release
    (fake_root / "revision").write_text("older")
    result = run_release(env, "--rollback-compatible", DIGEST)

    assert result.returncode == 0, result.stderr
    history = calls(fake_root)
    assert history.index("alembic upgrade head") < history.index(" up -d --no-build")
    assert (fake_root / "revision").read_text() == HEAD
    assert (fake_root / "running_id").read_text() == TARGET_ID


def test_failed_migration_leaves_source_container_running(fake_release):
    env, fake_root = fake_release
    (fake_root / "revision").write_text("older")
    env["FAKE_UPGRADE_FAIL"] = "1"
    result = run_release(env, "--rollback-compatible", DIGEST)

    assert result.returncode != 0
    assert "alembic upgrade head" in calls(fake_root)
    assert (fake_root / "running_id").read_text() == SOURCE_ID
    assert " up " not in calls(fake_root)


def test_resume_verifies_without_pull_or_migration(fake_release):
    env, fake_root = fake_release
    (fake_root / "running_id").write_text(TARGET_ID)
    (fake_root / "running_ref").write_text(DIGEST)
    state_dir = Path(env["DEPLOY_STATE_DIR"])
    state_dir.mkdir()
    (state_dir / "release-state.json").write_text(
        json.dumps(
            {
                "current": {"kind": "image", "ref": SOURCE_REF, "image_id": SOURCE_ID},
                "in_progress": {
                    "target": DIGEST,
                    "stage": "verification",
                    "rollback_allowed": "yes",
                },
            }
        )
    )
    result = run_release(env)

    assert result.returncode == 0, result.stderr
    history = calls(fake_root)
    assert " pull " not in history
    assert "alembic " not in history
    assert " up " not in history
    state = json.loads((state_dir / "release-state.json").read_text())
    assert state["current"]["ref"] == DIGEST
    assert state["previous"]["ref"] == SOURCE_REF

@pytest.mark.parametrize(
    "bad_ref",
    [
        "ghcr.io/abr-ya/ai-researcher-py:latest",
        DIGEST.replace("abr-ya", "someone-else"),
        DIGEST.replace("ghcr.io", "ghcrXio"),
        "ghcr.io/abr-ya/ai-researcher-py@sha256:" + "A" * 64,
    ],
)
def test_invalid_image_selection_stops_before_docker(fake_release, bad_ref):
    env, fake_root = fake_release
    result = run_release(env, bad_ref)

    assert result.returncode != 0
    assert not (fake_root / "calls").exists()
    assert (fake_root / "running_id").read_text() == SOURCE_ID


def test_insufficient_disk_stops_before_pull_or_switch(fake_release):
    env, fake_root = fake_release
    env["DEPLOY_MIN_FREE_MB"] = "999999999"
    result = run_release(env, DIGEST)

    assert result.returncode != 0
    assert "preflight demands" in result.stderr
    history = calls(fake_root)
    assert " pull " not in history
    assert " up " not in history


@pytest.mark.skipif(sys.platform != "linux", reason="flock is a Linux host check")
def test_concurrent_release_is_rejected(fake_release):
    import fcntl

    env, fake_root = fake_release
    state_dir = Path(env["DEPLOY_STATE_DIR"])
    state_dir.mkdir()
    with (state_dir / "lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = run_release(env, DIGEST)

    assert result.returncode != 0
    assert "another release holds" in result.stderr
    history = calls(fake_root)
    assert " pull " not in history
    assert " up " not in history


def test_idempotent_retry_does_not_restart(fake_release):
    env, fake_root = fake_release
    first = run_release(env, DIGEST)
    assert first.returncode == 0, first.stderr
    before = calls(fake_root)
    second = run_release(env, DIGEST)

    assert second.returncode == 0, second.stderr
    after = calls(fake_root)
    assert after.count(" up -d --no-build") == before.count(" up -d --no-build")
    log = Path(env["DEPLOY_STATE_DIR"]) / "deploy-log.jsonl"
    assert json.loads(log.read_text().splitlines()[-1])["result"] == "already-current"


def test_idempotent_expected_revision_mismatch_is_rejected(fake_release):
    env, fake_root = fake_release
    first = run_release(env, DIGEST)
    assert first.returncode == 0, first.stderr
    before = calls(fake_root)
    env["DEPLOY_EXPECTED_SHA"] = COMMIT_SHA
    env["FAKE_IMAGE_REVISION"] = OTHER_COMMIT_SHA

    second = run_release(env, DIGEST)

    assert second.returncode != 0
    assert "does not match the requested commit" in second.stderr
    after = calls(fake_root)
    assert after.count(" up -d --no-build") == before.count(" up -d --no-build")
    assert " pull " not in after[len(before) :]


def test_state_mismatch_refuses_a_second_release(fake_release):
    env, fake_root = fake_release
    first = run_release(env, DIGEST)
    assert first.returncode == 0, first.stderr
    state_file = Path(env["DEPLOY_STATE_DIR"]) / "release-state.json"
    state = json.loads(state_file.read_text())
    state["current"]["image_id"] = "sha256:" + "0" * 64
    state_file.write_text(json.dumps(state))
    before = calls(fake_root)
    second = run_release(env, DIGEST)

    assert second.returncode != 0
    assert "reconcile by hand" in second.stderr
    assert " up -d --no-build" not in calls(fake_root)[len(before) :]


def test_failed_pull_keeps_old_service_and_reports_failure(fake_release):
    env, fake_root = fake_release
    env["FAKE_PULL_FAIL"] = "1"
    result = run_release(env, DIGEST)

    assert result.returncode != 0
    assert (fake_root / "running_id").read_text() == SOURCE_ID
    assert " up " not in calls(fake_root)
    log = Path(env["DEPLOY_STATE_DIR"]) / "deploy-log.jsonl"
    assert json.loads(log.read_text().splitlines()[-1])["result"] == "failed"


def test_cached_pull_is_reported(fake_release):
    env, _ = fake_release
    result = run_release(env, DIGEST)

    assert result.returncode == 0, result.stderr
    log = Path(env["DEPLOY_STATE_DIR"]) / "deploy-log.jsonl"
    record = json.loads(log.read_text().splitlines()[-1])
    assert record["pull_result"] == "cached"
    assert record["pull_seconds"].endswith("s")
    assert record["digest"] == DIGEST


def _host_release_result(result: subprocess.CompletedProcess[str]) -> dict:
    lines = [
        line.split("=", 1)[1]
        for line in result.stdout.splitlines()
        if line.startswith("HOST_RELEASE_RESULT=")
    ]
    assert lines
    return json.loads(lines[-1])


def test_host_release_result_is_emitted_on_stdout(fake_release):
    env, _ = fake_release
    result = run_release(env, DIGEST)

    assert result.returncode == 0, result.stderr
    record = _host_release_result(result)
    assert record["result"] == "success"
    assert record["digest"] == DIGEST
    assert record["pull_result"] == "cached"
    assert record["migration_result"] == "already-at-head"
    assert record["smoke_finished_utc"].endswith("Z")


def test_host_release_result_reports_a_failed_release_after_rollback(fake_release):
    env, fake_root = fake_release
    env["FAKE_CANDIDATE_UNREADY"] = "1"

    result = run_release(env, DIGEST)

    assert result.returncode != 0
    assert (fake_root / "running_id").read_text() == SOURCE_ID
    record = _host_release_result(result)
    assert record["result"] == "failed"
    assert record["rollback"] == "restored"
    assert "smoke_finished_utc" not in record


def test_external_smoke_failure_is_recorded(fake_release):
    env, fake_root = fake_release
    env["FAKE_SMOKE_FAIL"] = "1"
    result = run_release(env, DIGEST)

    assert result.returncode != 0
    assert (fake_root / "running_id").read_text() == SOURCE_ID
    log = Path(env["DEPLOY_STATE_DIR"]) / "deploy-log.jsonl"
    record = json.loads(log.read_text().splitlines()[-1])
    assert record["result"] == "failed"
    assert record["rollback"] == "failed"


def test_rollback_failure_is_recorded_separately(fake_release):
    env, fake_root = fake_release
    env["FAKE_CANDIDATE_UNREADY"] = "1"
    env["FAKE_ROLLBACK_FAIL"] = "1"
    result = run_release(env, DIGEST)

    assert result.returncode != 0
    log = Path(env["DEPLOY_STATE_DIR"]) / "deploy-log.jsonl"
    record = json.loads(log.read_text().splitlines()[-1])
    assert record["result"] == "failed"
    assert record["rollback"] == "failed"
    state = json.loads((Path(env["DEPLOY_STATE_DIR"]) / "release-state.json").read_text())
    assert state["last_failure"]["target"] == DIGEST


COMMIT_SHA = "a" * 40
OTHER_COMMIT_SHA = "b" * 40


def test_matching_expected_revision_releases(fake_release):
    env, fake_root = fake_release
    env["DEPLOY_EXPECTED_SHA"] = COMMIT_SHA
    env["FAKE_IMAGE_REVISION"] = COMMIT_SHA

    result = run_release(env, DIGEST)

    assert result.returncode == 0, result.stderr
    assert (fake_root / "running_id").read_text() == TARGET_ID


@pytest.mark.parametrize("revision", [OTHER_COMMIT_SHA, ""])
def test_expected_revision_mismatch_stops_before_migration_and_switch(fake_release, revision):
    env, fake_root = fake_release
    (fake_root / "revision").write_text("older")
    env["DEPLOY_EXPECTED_SHA"] = COMMIT_SHA
    env["FAKE_IMAGE_REVISION"] = revision

    result = run_release(env, "--rollback-compatible", DIGEST)

    assert result.returncode != 0
    assert "does not match the requested commit" in result.stderr
    history = calls(fake_root)
    assert " pull " in history
    assert "alembic" not in history
    assert " up " not in history
    assert (fake_root / "running_id").read_text() == SOURCE_ID


def test_malformed_expected_revision_is_rejected_before_docker(fake_release):
    env, fake_root = fake_release
    env["DEPLOY_EXPECTED_SHA"] = "not-a-sha"

    result = run_release(env, DIGEST)

    assert result.returncode != 0
    assert "DEPLOY_EXPECTED_SHA" in result.stderr
    assert not (fake_root / "calls").exists()


def test_lock_handoff_without_the_descriptor_is_refused(fake_release):
    env, fake_root = fake_release
    env["DEPLOY_LOCK_HELD"] = "1"

    result = run_release(env, DIGEST)

    assert result.returncode != 0
    assert "DEPLOY_LOCK_HELD" in result.stderr
    history = calls(fake_root)
    assert " pull " not in history
    assert " up " not in history


@pytest.mark.skipif(sys.platform != "linux", reason="flock is a Linux host check")
def test_lock_handoff_requires_the_descriptor_to_already_hold_the_lock(fake_release):
    env, fake_root = fake_release
    state_dir = Path(env["DEPLOY_STATE_DIR"])
    state_dir.mkdir()
    command = (
        'exec 9>"$1"; '
        "export DEPLOY_LOCK_HELD=1; exec bash \"$2\" \"$3\""
    )

    result = subprocess.run(
        ["bash", "-c", command, "bash", str(state_dir / "lock"), str(SCRIPT), DIGEST],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        check=False,
        timeout=30,
    )

    assert result.returncode != 0
    assert "not held" in result.stderr
    history = calls(fake_root)
    assert " pull " not in history
    assert " up " not in history


@pytest.mark.skipif(sys.platform != "linux", reason="flock is a Linux host check")
def test_inherited_lock_handoff_is_accepted_and_serializes_others(fake_release):
    env, fake_root = fake_release
    state_dir = Path(env["DEPLOY_STATE_DIR"])
    state_dir.mkdir()
    command = (
        'exec 9>"$1"; flock -n 9 || exit 99; '
        "export DEPLOY_LOCK_HELD=1; exec bash \"$2\" \"$3\""
    )

    result = subprocess.run(
        ["bash", "-c", command, "bash", str(state_dir / "lock"), str(SCRIPT), DIGEST],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        check=False,
        timeout=30,
    )

    assert result.returncode == 0, result.stderr
    assert " up -d --no-build" in calls(fake_root)
