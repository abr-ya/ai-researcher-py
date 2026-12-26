"""Publishing must preserve the tested commit's identity and keep images public-safe."""

import json
import os
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
RELEASE = yaml.safe_load((ROOT / ".github/workflows/release.yml").read_text())
JOB = RELEASE["jobs"]["publish"]
STEPS = {step["id"]: step for step in JOB["steps"] if "id" in step}
RUNS = "\n".join(step["run"] for step in JOB["steps"] if "run" in step)
DEPLOY_JOB = RELEASE["jobs"]["deploy"]
DEPLOY_STEPS = {step["id"]: step for step in DEPLOY_JOB["steps"] if "id" in step}
DEPLOY_REPORT = next(
    step for step in DEPLOY_JOB["steps"] if step.get("name") == "Report deployment"
)
SHA = "a" * 40
DIGEST = "ghcr.io/abr-ya/ai-researcher-py@sha256:" + "b" * 64


def _assert_publish_gate(workflow: dict) -> None:
    triggers = workflow.get("on") or workflow.get(True)
    assert set(triggers) == {"workflow_run"}
    assert triggers["workflow_run"] == {
        "workflows": ["CI"],
        "types": ["completed"],
        "branches": ["master"],
    }
    condition = workflow["jobs"]["publish"]["if"]
    assert "github.event.workflow_run.conclusion == 'success'" in condition
    assert "github.event.workflow_run.event == 'push'" in condition
    assert "github.event.workflow_run.head_branch == 'master'" in condition
    assert "||" not in condition
    assert "github.event.workflow_run.head_repository.full_name == github.repository" in condition
    assert "needs.select.result == 'success'" in condition
    assert "needs.select.outputs.api == 'true'" in condition
    assert workflow["jobs"]["publish"]["needs"] == "select"
    checkout = next(
        step for step in workflow["jobs"]["publish"]["steps"]
        if step.get("uses", "").startswith("actions/checkout@")
    )
    assert checkout["with"]["ref"] == "${{ github.event.workflow_run.head_sha }}"


def test_release_is_gated_on_the_exact_successful_master_push():
    _assert_publish_gate(RELEASE)
    assert RELEASE["permissions"] == {}
    assert JOB["permissions"] == {"contents": "read", "packages": "write"}
    select = RELEASE["jobs"]["select"]
    assert select["if"] == (
        "${{ github.event.workflow_run.conclusion == 'success' && "
        "github.event.workflow_run.event == 'push' && "
        "github.event.workflow_run.head_branch == 'master' && "
        "github.event.workflow_run.head_repository.full_name == github.repository }}"
    )
    assert select["permissions"] == {"contents": "read", "actions": "read"}
    assert select["outputs"]["api"] == "${{ steps.select.outputs.api }}"
    assert select["outputs"]["demo"] == "${{ steps.select.outputs.demo }}"
    assert select["outputs"]["api_previous_sha"] == "${{ steps.select.outputs.api_previous_sha }}"
    assert select["outputs"]["demo_previous_sha"] == "${{ steps.select.outputs.demo_previous_sha }}"
    assert JOB["concurrency"]["cancel-in-progress"] is False
    assert JOB["outputs"]["digest"] == "${{ steps.publish.outputs.digest }}"
    assert "github.event.workflow_run.head_sha" in JOB["concurrency"]["group"]


@pytest.mark.parametrize(
    ("field", "replacement"),
    [("conclusion", "failure"), ("event", "pull_request"), ("head_branch", "dev")],
)
def test_gate_rejects_unsafe_conditions(field: str, replacement: str):
    unsafe = deepcopy(RELEASE)
    condition = unsafe["jobs"]["publish"]["if"]
    unsafe["jobs"]["publish"]["if"] = condition.replace(
        f"github.event.workflow_run.{field} == '",
        f"github.event.workflow_run.{field} == '{replacement}' && 'unused' == '",
    )
    with pytest.raises(AssertionError):
        _assert_publish_gate(unsafe)


def test_image_identity_and_failed_closed_republish():
    assert JOB["env"]["SHA"] == "${{ github.event.workflow_run.head_sha }}"
    assert "ghcr.io/${GITHUB_REPOSITORY,,}" in STEPS["image"]["run"]
    assert "docker manifest inspect \"$IMAGE:$SHA\"" in RUNS
    assert "refusing to replace its digest" in RUNS
    assert "Could not establish that the SHA tag is absent" in RUNS
    assert "--platform linux/amd64" in STEPS["build"]["run"]
    assert "--label \"org.opencontainers.image.source=" in STEPS["build"]["run"]
    assert "--label \"org.opencontainers.image.revision=$SHA\"" in STEPS["build"]["run"]
    assert "docker push \"$IMAGE:$SHA\"" in STEPS["publish"]["run"]
    assert ".RepoDigests" in STEPS["publish"]["run"]
    assert "sha256:[0-9a-f]{64}" in STEPS["publish"]["run"]
    assert "echo \"digest=$digest\"" in STEPS["publish"]["run"]


def test_public_candidate_contains_only_runtime_inputs():
    dockerfile = (ROOT / "docker/Dockerfile").read_text()
    dockerignore = (ROOT / ".dockerignore").read_text().splitlines()
    runtime = dockerfile.split(" AS runtime\n", 1)[1]
    assert "USER app" in runtime
    assert "COPY . " not in runtime
    assert "DATABASE_URL" not in runtime.split("\n", 1)[1].split("ENTRYPOINT", 1)[0]
    assert "API_KEY" not in runtime.split("\n", 1)[1].split("ENTRYPOINT", 1)[0]
    assert {".env", ".env.*", ".git", "tests", "docs", "openspec"} <= set(dockerignore)
    assert "docker run --rm --entrypoint sh" in RUNS
    assert "test ! -e" in RUNS


def test_every_run_reports_completed_timings_without_false_success():
    assert STEPS["start"]["run"].count("monotonic_ns()") == 1
    assert "monotonic_ns()" in STEPS["build"]["run"]
    assert "monotonic_ns()" in STEPS["publish"]["run"]
    assert "cached_steps=" in STEPS["build"]["run"]
    report = next(step for step in JOB["steps"] if step["name"] == "Report publication")
    assert report["if"] == "always()"
    assert report["env"]["PUBLISH_OUTCOME"] == "${{ steps.publish.outcome }}"
    assert "- Build: $BUILD_SECONDS s" in report["run"]
    assert "- Registry push: $PUBLISH_SECONDS s" in report["run"]
    assert "- Publishing job elapsed:" in report["run"]
    assert "- Uncompressed image: $IMAGE_BYTES bytes" in report["run"]
    assert "[ \"$PUBLISH_OUTCOME\" = success ] && [ -n \"$DIGEST\" ]" in report["run"]
    assert "- Result: failed or incomplete" in report["run"]


def test_every_run_script_has_valid_bash_syntax():
    for job in RELEASE["jobs"].values():
        for step in job.get("steps", []):
            if "run" in step:
                subprocess.run(["bash", "-n"], input=step["run"], text=True, check=True)


def test_every_embedded_python_block_compiles():
    for job_name, job in RELEASE["jobs"].items():
        for step in job.get("steps", []):
            run = step.get("run", "")
            if "<<'PY'\n" not in run:
                continue
            body = run.split("<<'PY'\n", 1)[1].split("\nPY", 1)[0]
            compile(body, f"{job_name}:{step.get('name')}", "exec")


def _assert_deploy_gate(workflow: dict) -> None:
    condition = workflow["jobs"]["deploy"]["if"]
    for clause in (
        "github.event.workflow_run.conclusion == 'success'",
        "github.event.workflow_run.event == 'push'",
        "github.event.workflow_run.head_branch == 'master'",
        "github.event.workflow_run.head_repository.full_name == github.repository",
        "needs.select.result == 'success'",
        "needs.select.outputs.api == 'true'",
        "needs.publish.result == 'success'",
        "needs.publish.outputs.digest != ''",
    ):
        assert clause in condition
    assert "||" not in condition


def _assert_deploy_contract(workflow: dict) -> None:
    _assert_deploy_gate(workflow)
    job = workflow["jobs"]["deploy"]
    assert job["needs"] == ["select", "publish"]
    assert job["environment"] == "production"
    assert job["permissions"] == {"actions": "read"}
    assert job["timeout-minutes"] > 0
    assert job["concurrency"] == {
        "group": "production",
        "cancel-in-progress": False,
    }
    for name, other in workflow["jobs"].items():
        if name != "deploy":
            assert "secrets." not in yaml.safe_dump(other)


def test_deploy_job_is_gated_and_serialized_in_the_production_environment():
    _assert_deploy_contract(RELEASE)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda workflow: workflow["jobs"]["deploy"].__setitem__("environment", "dev"),
        lambda workflow: workflow["jobs"]["deploy"].__setitem__("needs", ["publish"]),
        lambda workflow: workflow["jobs"]["deploy"].__setitem__(
            "permissions", {"packages": "write"}
        ),
        lambda workflow: workflow["jobs"]["deploy"]["concurrency"].__setitem__(
            "cancel-in-progress", True
        ),
        lambda workflow: workflow["jobs"]["deploy"]["concurrency"].__setitem__(
            "group", "production-${{ github.event.workflow_run.head_sha }}"
        ),
        lambda workflow: workflow["jobs"]["publish"]["steps"][-1]["env"].__setitem__(
            "DEPLOY", "${{ secrets.DEPLOY_SSH_KEY }}"
        ),
    ],
)
def test_deploy_contract_rejects_unsafe_environment_concurrency_or_secret_exposure(mutate):
    unsafe = deepcopy(RELEASE)
    mutate(unsafe)

    with pytest.raises(AssertionError):
        _assert_deploy_contract(unsafe)


@pytest.mark.parametrize(
    ("replacement", "unsafe_clause"),
    [
        ("failure", "needs.publish.result == 'success'"),
        ("pull_request", "needs.publish.result == 'success'"),
    ],
)
def test_deploy_gate_rejects_unsafe_conditions(replacement: str, unsafe_clause: str):
    unsafe = deepcopy(RELEASE)
    condition = unsafe["jobs"]["deploy"]["if"]
    unsafe["jobs"]["deploy"]["if"] = condition.replace(
        "github.event.workflow_run.event == 'push'",
        f"github.event.workflow_run.event == '{replacement}' && 'unused' == 'push'",
    )
    assert unsafe_clause in condition
    with pytest.raises(AssertionError):
        _assert_deploy_gate(unsafe)


def test_deploy_job_rejects_missing_publication_result_or_digest():
    unsafe = deepcopy(RELEASE)
    condition = unsafe["jobs"]["deploy"]["if"]
    unsafe["jobs"]["deploy"]["if"] = condition.replace(
        "&& needs.publish.result == 'success'", ""
    )
    with pytest.raises(AssertionError):
        _assert_deploy_gate(unsafe)


def test_publisher_metrics_are_job_outputs_for_the_deploy_summary():
    assert JOB["outputs"]["started_utc"] == "${{ steps.start.outputs.utc }}"
    assert JOB["outputs"]["finished_utc"] == "${{ steps.report.outputs.finished_utc }}"
    assert JOB["outputs"]["build_seconds"] == "${{ steps.build.outputs.seconds }}"
    assert JOB["outputs"]["publish_seconds"] == "${{ steps.publish.outputs.seconds }}"
    assert JOB["outputs"]["cached_steps"] == "${{ steps.build.outputs.cached_steps }}"
    assert JOB["outputs"]["image_bytes"] == "${{ steps.build.outputs.bytes }}"
    assert STEPS["report"]["id"] == "report"
    assert 'echo "finished_utc=$finished_utc" >> "$GITHUB_OUTPUT"' in STEPS["report"]["run"]


def test_deploy_job_uses_only_environment_scoped_credentials():
    deploy_text = yaml.safe_dump(DEPLOY_JOB)
    assert "DEPLOY_SSH_KEY" in deploy_text
    assert "DEPLOY_KNOWN_HOSTS" in deploy_text
    assert "secrets.DEPLOY_SSH_KEY" in DEPLOY_STEPS["deploy"]["env"]["DEPLOY_SSH_KEY"]
    assert "secrets.DEPLOY_KNOWN_HOSTS" in DEPLOY_STEPS["deploy"]["env"]["DEPLOY_KNOWN_HOSTS"]
    assert DEPLOY_STEPS["deploy"]["env"]["DEPLOY_HOST"] == "${{ vars.DEPLOY_HOST }}"
    assert DEPLOY_STEPS["deploy"]["env"]["DEPLOY_USER"] == "${{ vars.DEPLOY_USER }}"
    for name, job in RELEASE["jobs"].items():
        if name == "deploy":
            continue
        assert "secrets." not in yaml.safe_dump(job)
        assert "DEPLOY_SSH_KEY" not in yaml.safe_dump(job)
        assert "DEPLOY_KNOWN_HOSTS" not in yaml.safe_dump(job)
        assert "environment" not in job
    assert "secrets." not in yaml.safe_dump(DEPLOY_REPORT)
    assert "DEPLOY_SSH_KEY" not in yaml.safe_dump(DEPLOY_REPORT)
    assert "DEPLOY_KNOWN_HOSTS" not in yaml.safe_dump(DEPLOY_REPORT)


def test_deploy_transfers_exact_identity_with_strict_host_verification():
    deploy = DEPLOY_STEPS["deploy"]
    env = deploy["env"]
    assert env["SHA"] == "${{ github.event.workflow_run.head_sha }}"
    assert env["PUBLISHED_SHA"] == "${{ needs.publish.outputs.sha }}"
    assert env["DIGEST"] == "${{ needs.publish.outputs.digest }}"
    run = deploy["run"]
    assert '[ "$SHA" = "$PUBLISHED_SHA" ]' in run
    assert "^[0-9a-f]{40}$" in run
    assert 'ghcr.io/${GITHUB_REPOSITORY,,}' in run
    assert "sha256:*" in run
    assert "timeout --signal=TERM --kill-after=20s 600" in run
    for option in (
        "IdentitiesOnly=yes",
        "BatchMode=yes",
        "PasswordAuthentication=no",
        "KbdInteractiveAuthentication=no",
        "StrictHostKeyChecking=yes",
        'UserKnownHostsFile="$ssh_dir/known_hosts"',
        "GlobalKnownHostsFile=/dev/null",
        "UpdateHostKeys=no",
    ):
        assert option in run
    assert '"$DEPLOY_USER@$DEPLOY_HOST" "$SHA $DIGEST"' in run
    assert 'trap cleanup EXIT' in run
    assert 'HOST_RELEASE_RESULT=' in run
    assert 'record.get("digest") != expected_digest' in run
    assert 'result not in ("success", "already-current")' in run
    assert 'smoke_finished_utc' in run


def _deploy_report_script() -> str:
    run = DEPLOY_REPORT["run"]
    marker = "python3 - <<'PY'\n"
    start = run.index(marker) + len(marker)
    end = run.index("\nPY", start)
    return run[start:end]


def _run_deploy_report(
    tmp_path: Path,
    record: dict | None,
    deploy_log: Path | None = None,
    **overrides: str,
):
    log = deploy_log or (tmp_path / "deploy.log")
    if record is not None and deploy_log is None:
        log.write_text(
            "release-trigger: checkout updated\n"
            "HOST_RELEASE_RESULT=" + json.dumps(record) + "\n",
            encoding="utf-8",
        )
    summary = tmp_path / "summary.md"
    env = os.environ.copy()
    env.update(
        {
            "SHA": SHA,
            "DIGEST": DIGEST,
            "CI_CREATED_AT": "2026-12-17T10:00:00Z",
            "PUBLISH_RESULT": "success",
            "PUBLISH_STARTED_UTC": "2026-12-17T09:58:00Z",
            "PUBLISH_FINISHED_UTC": "2026-12-17T09:59:00Z",
            "BUILD_SECONDS": "45",
            "PUBLISH_SECONDS": "8",
            "CACHED_STEPS": "3",
            "IMAGE_BYTES": "123456",
            "DEPLOY_OUTCOME": "success",
            "DEPLOY_EXIT_CODE": "0",
            "DEPLOY_STARTED_UTC": "2026-12-17T09:59:05Z",
            "DEPLOY_FINISHED_UTC": "2026-12-17T10:00:25Z",
            "DEPLOY_LOG": str(log),
            "GITHUB_STEP_SUMMARY": str(summary),
        }
    )
    env.update(overrides)
    result = subprocess.run(
        [sys.executable, "-c", _deploy_report_script()],
        env=env,
        text=True,
        capture_output=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    return summary.read_text(encoding="utf-8")


def test_deploy_report_renders_success_with_pull_cache_smoke_and_elapsed(tmp_path):
    record = {
        "utc": "2026-12-17T10:00:20Z",
        "digest": DIGEST,
        "result": "success",
        "pull_seconds": "3.2s",
        "pull_result": "downloaded",
        "migration_seconds": "0.0s",
        "migration_result": "already-at-head",
        "health_seconds": "1.4s",
        "smoke_seconds": "2.1s",
        "smoke_finished_utc": "2026-12-17T10:00:20Z",
    }

    summary = _run_deploy_report(tmp_path, record)

    assert "## Production deployment" in summary
    assert f"- Commit: `{SHA}`" in summary
    assert f"- Digest: `{DIGEST}`" in summary
    assert "- Build: 45 s" in summary
    assert "- Registry push: 8 s" in summary
    assert "- VPS pull: 3.2s (downloaded)" in summary
    assert "- Migration: already-at-head (0.0s)" in summary
    assert "- External HTTPS smoke: 2.1s" in summary
    assert "- Result: success" in summary
    assert "- CI-created-to-verified-production: 20 s" in summary
    assert "failed" not in summary.lower()


def test_deploy_report_keeps_rollback_failure_visible_without_success_duration(tmp_path):
    record = {
        "utc": "2026-12-17T10:00:20Z",
        "digest": DIGEST,
        "result": "failed",
        "rollback": "restored",
        "stage": "verification",
    }

    summary = _run_deploy_report(
        tmp_path,
        record,
        DEPLOY_OUTCOME="failure",
        DEPLOY_EXIT_CODE="1",
    )

    assert "- Result: failed (rollback: restored)" in summary
    assert "- Rollback: restored" in summary
    assert "- Failed stage: verification" in summary
    assert "Result: success" not in summary
    assert "CI-created-to-verified-production" not in summary


def test_deploy_report_records_a_missing_host_result_as_failure(tmp_path):
    summary = _run_deploy_report(
        tmp_path,
        None,
        DEPLOY_OUTCOME="failure",
        DEPLOY_EXIT_CODE="255",
    )

    assert "- Result: failed (exit code 255)" in summary
    assert "- Host release result: unavailable" in summary
    assert "Result: success" not in summary


def _run_deploy_step_with_fake_ssh(
    tmp_path: Path, host_output: str, exit_code: int
) -> tuple[subprocess.CompletedProcess[str], dict[str, str], list[str], Path]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    args_file = tmp_path / "ssh-args.txt"
    output_file = tmp_path / "ssh-output.txt"
    output_file.write_text(host_output, encoding="utf-8")
    fake_ssh = bin_dir / "ssh"
    fake_ssh.write_text(
        "#!/usr/bin/env bash\n"
        'printf "%s\\n" "$@" > "$FAKE_SSH_ARGS"\n'
        'cat "$FAKE_SSH_OUTPUT"\n'
        'exit "$FAKE_SSH_EXIT"\n',
        encoding="utf-8",
    )
    fake_ssh.chmod(0o755)
    github_output = tmp_path / "github-output"
    env = os.environ.copy()
    env.update(
        {
            "PATH": f"{bin_dir}{os.pathsep}{env['PATH']}",
            "RUNNER_TEMP": str(tmp_path),
            "GITHUB_OUTPUT": str(github_output),
            "GITHUB_REPOSITORY": "abr-ya/ai-researcher-py",
            "FAKE_SSH_ARGS": str(args_file),
            "FAKE_SSH_OUTPUT": str(output_file),
            "FAKE_SSH_EXIT": str(exit_code),
            "SHA": SHA,
            "PUBLISHED_SHA": SHA,
            "DIGEST": DIGEST,
            "DEPLOY_SSH_KEY": "fake-private-key-material\n",
            "DEPLOY_KNOWN_HOSTS": "vps.example ssh-ed25519 fake\n",
            "DEPLOY_HOST": "vps.example",
            "DEPLOY_USER": "github-deploy",
        }
    )
    result = subprocess.run(
        ["bash", "-c", DEPLOY_STEPS["deploy"]["run"]],
        env=env,
        text=True,
        capture_output=True,
        check=False,
        timeout=30,
    )
    outputs = {}
    if github_output.exists():
        for line in github_output.read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition("=")
            outputs[key] = value
    ssh_args = args_file.read_text(encoding="utf-8").splitlines() if args_file.exists() else []
    return result, outputs, ssh_args, tmp_path / "deploy.log"


@pytest.mark.skipif(sys.platform != "linux", reason="deploy job shell runs on Linux")
def test_deploy_step_against_disposable_ssh_target_success_and_failure(tmp_path):
    success_record = {
        "utc": "2026-12-17T10:00:20Z",
        "digest": DIGEST,
        "result": "success",
        "pull_seconds": "1.2s",
        "pull_result": "cached",
        "migration_result": "already-at-head",
        "migration_seconds": "0.0s",
        "smoke_seconds": "2.0s",
        "smoke_finished_utc": "2026-12-17T10:00:20Z",
    }
    result, outputs, ssh_args, log = _run_deploy_step_with_fake_ssh(
        tmp_path,
        "release-trigger: checkout updated\n"
        "HOST_RELEASE_RESULT="
        + json.dumps(success_record)
        + "\n",
        0,
    )
    assert result.returncode == 0, result.stderr
    assert outputs["exit_code"] == "0"
    assert outputs["started_utc"].endswith("Z")
    assert outputs["finished_utc"].endswith("Z")
    assert "StrictHostKeyChecking=yes" in ssh_args
    assert "GlobalKnownHostsFile=/dev/null" in ssh_args
    assert f"{SHA} {DIGEST}" in ssh_args
    assert not (tmp_path / "deploy-ssh").exists()
    assert "HOST_RELEASE_RESULT=" in log.read_text(encoding="utf-8")
    success_summary = _run_deploy_report(
        tmp_path,
        None,
        deploy_log=log,
        DEPLOY_OUTCOME="success",
        DEPLOY_EXIT_CODE=outputs["exit_code"],
        DEPLOY_STARTED_UTC=outputs["started_utc"],
        DEPLOY_FINISHED_UTC=outputs["finished_utc"],
    )
    assert "- Result: success" in success_summary
    assert "- VPS pull: 1.2s (cached)" in success_summary
    assert "- CI-created-to-verified-production: 20 s" in success_summary

    failure_dir = tmp_path / "failed"
    failure_dir.mkdir()
    failure_record = {
        "utc": "2026-12-17T10:00:20Z",
        "digest": DIGEST,
        "result": "failed",
        "rollback": "restored",
        "stage": "verification",
    }
    failed, failed_outputs, _, failed_log = _run_deploy_step_with_fake_ssh(
        failure_dir,
        "HOST_RELEASE_RESULT=" + json.dumps(failure_record) + "\n",
        1,
    )
    assert failed.returncode == 1
    assert failed_outputs["exit_code"] == "1"
    assert not (failure_dir / "deploy-ssh").exists()
    failure_summary = _run_deploy_report(
        failure_dir,
        None,
        deploy_log=failed_log,
        DEPLOY_OUTCOME="failure",
        DEPLOY_EXIT_CODE=failed_outputs["exit_code"],
        DEPLOY_STARTED_UTC=failed_outputs["started_utc"],
        DEPLOY_FINISHED_UTC=failed_outputs["finished_utc"],
    )
    assert "- Result: failed (rollback: restored)" in failure_summary
    assert "CI-created-to-verified-production" not in failure_summary


@pytest.mark.parametrize(
    ("override", "message"),
    [
        (
            {"DIGEST": "ghcr.io/someone-else/ai-researcher-py@sha256:" + "b" * 64},
            "malformed or belongs to another repository",
        ),
        ({"PUBLISHED_SHA": "c" * 40}, "published SHA differs from the verified CI head"),
        ({"DEPLOY_SSH_KEY": ""}, "production SSH secrets are missing"),
    ],
)
def test_deploy_step_rejects_invalid_identity_or_missing_credentials(
    override, message, tmp_path
):
    env = os.environ.copy()
    env.update(
        {
            "RUNNER_TEMP": str(tmp_path),
            "GITHUB_OUTPUT": str(tmp_path / "out"),
            "GITHUB_REPOSITORY": "abr-ya/ai-researcher-py",
            "SHA": SHA,
            "PUBLISHED_SHA": SHA,
            "DIGEST": DIGEST,
            "DEPLOY_SSH_KEY": "fake-key",
            "DEPLOY_KNOWN_HOSTS": "vps.example ssh-ed25519 fake",
            "DEPLOY_HOST": "vps.example",
            "DEPLOY_USER": "github-deploy",
        }
    )
    env.update(override)
    result = subprocess.run(
        ["bash", "-c", DEPLOY_STEPS["deploy"]["run"]],
        env=env,
        text=True,
        capture_output=True,
        check=False,
        timeout=30,
    )
    assert result.returncode != 0
    assert message in result.stderr
    assert not (tmp_path / "deploy-ssh").exists()


def test_selection_job_reads_state_artifacts_and_runs_the_selector():
    job = RELEASE["jobs"]["select"]
    steps = {step["name"]: step for step in job["steps"]}
    checkout = steps["Check out verified commit history"]
    assert checkout["uses"] == "actions/checkout@v7.0.1"
    assert checkout["with"]["ref"] == "${{ github.event.workflow_run.head_sha }}"
    assert checkout["with"]["fetch-depth"] == 0
    fetch = steps["Fetch per-component release state artifacts"]["run"]
    assert "ops/release-selection.py fetch-state" in fetch
    assert "--artifact-name release-state-api" in fetch
    assert "--artifact-name release-state-demo" in fetch
    fetch_env = steps["Fetch per-component release state artifacts"]["env"]
    assert fetch_env["GH_TOKEN"] == "${{ github.token }}"
    select = steps["Select release targets"]
    assert select["id"] == "select"
    run = select["run"]
    assert "git fetch --no-tags origin +refs/heads/master:refs/remotes/origin/master" in run
    assert 'MASTER_SHA="$(git rev-parse origin/master)"' in run
    assert "ops/release-selection.py select" in run
    assert '--master-sha "$MASTER_SHA"' in run
    assert '--github-output "$GITHUB_OUTPUT"' in run
    assert '--summary-path "$GITHUB_STEP_SUMMARY"' in run


def test_demo_release_is_called_after_the_api_order_and_skips_when_api_fails():
    job = RELEASE["jobs"]["demo"]
    assert job["needs"] == ["select", "publish", "deploy"]
    assert job["uses"] == "./.github/workflows/react-release.yml"
    assert job["with"]["sha"] == "${{ github.event.workflow_run.head_sha }}"
    assert job["with"]["previous_sha"] == "${{ needs.select.outputs.demo_previous_sha }}"
    assert job["secrets"] == "inherit"
    assert job["permissions"] == {"contents": "read", "actions": "read"}
    condition = job["if"]
    assert "!cancelled()" in condition
    assert "needs.select.result == 'success'" in condition
    assert "needs.select.outputs.demo == 'true'" in condition
    assert "needs.publish.result != 'failure'" in condition
    assert "needs.deploy.result != 'failure'" in condition
    assert "||" not in condition


def test_deploy_uploads_api_release_state_only_after_a_successful_deployment():
    steps = {step["name"]: step for step in DEPLOY_JOB["steps"]}
    write = steps["Write API release state"]
    upload = steps["Upload API release state artifact"]
    assert write["if"] == "${{ steps.deploy.outcome == 'success' }}"
    assert write["env"]["SHA"] == "${{ github.event.workflow_run.head_sha }}"
    assert write["env"]["DIGEST"] == "${{ needs.publish.outputs.digest }}"
    assert '"component": "api"' in write["run"]
    assert '"sha": sys.argv[2]' in write["run"]
    assert '"digest": sys.argv[3]' in write["run"]
    assert '"recorded_at"' in write["run"]
    assert upload["if"] == "${{ steps.deploy.outcome == 'success' }}"
    assert upload["uses"] == "actions/upload-artifact@v4.6.2"
    assert upload["with"]["name"] == "release-state-api"
    assert upload["with"]["path"] == "${{ runner.temp }}/api-release-state.json"
    assert upload["with"]["if-no-files-found"] == "error"
    assert upload["with"]["retention-days"] == 90


def test_selective_release_report_records_both_components_separately():
    job = RELEASE["jobs"]["report"]
    assert job["needs"] == ["select", "publish", "deploy", "demo"]
    assert job["if"].startswith("${{ always() && ")
    assert "needs.select.result == 'success'" in job["if"]
    assert job["permissions"] == {}
    assert "secrets." not in yaml.safe_dump(job)
    step = job["steps"][0]
    for name in (
        "SHA",
        "API_TARGET",
        "DEMO_TARGET",
        "API_PREVIOUS_SHA",
        "DEMO_PREVIOUS_SHA",
        "PUBLISH_RESULT",
        "DEPLOY_RESULT",
        "DEMO_RESULT",
        "PUBLISH_DIGEST",
    ):
        assert name in step["env"]
    body = step["run"].split("<<'PY'\n", 1)[1].split("\nPY", 1)[0]
    assert "## Selective release summary" in body
    assert "API target:" in body
    assert "Demo target:" in body
    assert "Outcome:" in body
