"""Contract checks for the manually triggered React release workflow."""

import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "react-release.yml"
SOURCE = WORKFLOW_PATH.read_text(encoding="utf-8")
WORKFLOW = yaml.safe_load(SOURCE)
TRIGGERS = WORKFLOW.get("on") or WORKFLOW.get(True)
PACKAGE = WORKFLOW["jobs"]["package"]
VERIFY = WORKFLOW["jobs"]["verify"]
DELIVER = WORKFLOW["jobs"]["deliver"]


def _steps(job: dict) -> dict[str, dict]:
    return {step["name"]: step for step in job["steps"]}


def _commands(job: dict) -> str:
    return "\n".join(step["run"] for step in job["steps"] if "run" in step)


def test_demo_release_is_manual_and_checks_only_the_exact_sha():
    assert set(TRIGGERS) == {"workflow_dispatch", "workflow_call"}
    for trigger_name in ("workflow_dispatch", "workflow_call"):
        inputs = TRIGGERS[trigger_name]["inputs"]
        assert set(inputs) == {"sha", "previous_sha"}
        assert inputs["sha"]["required"] is True
        assert inputs["sha"]["type"] == "string"
        assert inputs["previous_sha"]["required"] is False
        assert inputs["previous_sha"]["type"] == "string"
    # Environment secrets are inherited from the automatic caller; declaring them as
    # required here makes GitHub reject the inherited call before the job runs.
    assert "secrets" not in TRIGGERS["workflow_call"]

    assert WORKFLOW["permissions"] == {}
    for job in (PACKAGE, VERIFY, DELIVER):
        assert job["permissions"] == {"contents": "read", "actions": "read"}
        assert job["timeout-minutes"] > 0
    # The packaging and verification jobs stay secret-free; only the
    # react-production Environment feeds the delivery job.
    for job in (PACKAGE, VERIFY):
        assert "secrets." not in yaml.safe_dump(job)
    assert "DATABASE_URL" not in SOURCE
    assert "API_KEY" not in SOURCE


def test_deliver_job_is_environment_scoped_serialized_and_read_only():
    assert DELIVER["needs"] == ["package", "verify"]
    assert DELIVER["environment"] == "react-production"
    concurrency = DELIVER["concurrency"]
    assert concurrency["group"] == "react-production"
    assert concurrency["cancel-in-progress"] is False


def test_deliver_job_uses_only_the_react_production_environment_credentials():
    deliver_yaml = yaml.safe_dump(DELIVER)

    assert deliver_yaml.count("secrets.") == 4
    assert "secrets.DEPLOY_SSH_KEY" in deliver_yaml
    assert "secrets.DEPLOY_KNOWN_HOSTS" in deliver_yaml
    assert "DEPLOY_SSH_KEY: ${{ secrets.DEPLOY_SSH_KEY }}" in deliver_yaml
    assert "DEPLOY_KNOWN_HOSTS: ${{ secrets.DEPLOY_KNOWN_HOSTS }}" in deliver_yaml
    assert "vars.DEPLOY_HOST" in deliver_yaml
    assert "vars.DEPLOY_USER" in deliver_yaml
    assert "vars.DEPLOY_BASE_URL" in deliver_yaml
    assert "DATABASE_URL" not in deliver_yaml
    assert "API_KEY" not in deliver_yaml


def test_deliver_job_uploads_and_publishes_the_exact_verified_identity():
    steps = _steps(DELIVER)

    checkout = steps["Check out exact released commit"]
    assert checkout["uses"] == "actions/checkout@v7.0.1"
    assert checkout["with"]["ref"] == "${{ inputs.sha }}"
    assert checkout["with"]["persist-credentials"] is False

    download = steps["Download sealed demo artifact"]
    assert download["uses"] == "actions/download-artifact@v4.3.0"
    assert download["with"]["name"] == "react-artifact-${{ inputs.sha }}"
    assert download["with"]["path"] == "${{ runner.temp }}/react-artifact"

    verify = steps["Verify the downloaded artifact again"]["run"]
    assert "python3 ops/react-artifact.py verify" in verify
    assert '--sha "${{ inputs.sha }}"' in verify
    assert '--checksum "${{ needs.package.outputs.archive_sha256 }}"' in verify
    assert '--bytes "${{ needs.package.outputs.archive_bytes }}"' in verify

    deliver = steps["Deliver and publish over the restricted channel"]
    assert deliver["id"] == "deliver"
    run = deliver["run"]

    # Fail closed on malformed identity or missing Environment data.
    assert "[[ \"$SHA\" =~ ^[0-9a-f]{40}$ ]]" in run
    assert "[[ \"$CHECKSUM\" =~ ^[0-9a-f]{64}$ ]]" in run
    assert "The react-production SSH secrets are missing." in run
    assert "The react-production host metadata is missing." in run

    # Strict host-key checking, dedicated key files with cleanup.
    assert "-o StrictHostKeyChecking=yes" in run
    assert "-o UserKnownHostsFile=\"$ssh_dir/known_hosts\"" in run
    assert "-o GlobalKnownHostsFile=/dev/null" in run
    assert "-o IdentitiesOnly=yes" in run
    assert 'chmod 600 "$ssh_dir/id_ed25519" "$ssh_dir/known_hosts"' in run
    assert "trap cleanup EXIT" in run

    # The two fixed forced-command operations, bounded in time.
    assert "timeout --signal=TERM --kill-after=20s" in run
    assert 'ssh "${ssh_common[@]}" "$DEPLOY_USER@$DEPLOY_HOST" "$SHA $CHECKSUM $BYTES"' in run
    assert "< \"$archive\"" in run
    assert '"publish $SHA"' in run

    # The exact staged timings feed the run report.
    for output in (
        "upload_started_utc",
        "upload_finished_utc",
        "upload_seconds",
        "publish_started_utc",
        "publish_finished_utc",
        "publish_seconds",
    ):
        assert f"{output}=" in run


def test_deliver_job_verifies_the_published_demo_over_https():
    steps = _steps(DELIVER)

    verify = steps["Verify the published demo over HTTPS"]
    assert verify["id"] == "verify"
    run = verify["run"]
    assert "ops/react-release-verify.py" in run
    assert '--base-url "$DEPLOY_BASE_URL"' in run
    assert "--sha '${{ inputs.sha }}'" in run
    # Bounded in time, with the result kept for the report.
    assert "timeout --signal=TERM --kill-after=10s 120" in run
    assert "> \"$RUNNER_TEMP/react-verify.json\"" in run
    assert "The published demo did not pass the post-switch HTTPS verification." in run


def test_deliver_job_reports_every_run_without_ever_claiming_false_success():
    steps = _steps(DELIVER)

    report = steps["Report release"]
    assert report["if"] == "always()"
    report_yaml = yaml.safe_dump(report)
    assert "secrets." not in report_yaml

    body = report["run"].split("<<'PY'\n", 1)[1].split("\nPY", 1)[0]
    compile(body, "report", "exec")

    for needle in (
        "Requested SHA",
        "Served SHA",
        "Staged upload",
        "Staged publication",
        "HTTPS verification",
        "Result: success",
        "Result: failed",
        "--rollback",
        "the API service and",
    ):
        assert needle in body, needle

    # Success is claimed only when every stage succeeded and the served
    # identity equals the requested one.
    assert 'served_sha == sha' in body
    assert "verification result did not match the requested identity" in body
    # A failure names its last completed stage, never a false success.
    assert "delivery failed before publication" in body
    assert "verification did not start" in body
    assert "HTTPS verification failed" in body


def test_package_job_verifies_master_ci_and_builds_from_the_exact_sha():
    steps = _steps(PACKAGE)
    checkout = steps["Check out exact requested commit"]
    assert checkout["uses"] == "actions/checkout@v7.0.1"
    assert checkout["with"]["ref"] == "${{ inputs.sha }}"
    assert checkout["with"]["fetch-depth"] == 0
    assert checkout["with"]["persist-credentials"] is False

    run = _commands(PACKAGE)
    assert "^[0-9a-f]{40}$" in run
    assert 'test "$(git rev-parse HEAD)" = "$SHA"' in run
    assert "git merge-base --is-ancestor \"$SHA\" origin/master" in run
    assert "actions/workflows/ci.yml/runs" in run
    assert '"event": "push"' in run
    assert '"branch": "master"' in run
    assert '"status": "completed"' in run
    assert 'run.get("conclusion") == "success"' in run
    assert 'run.get("head_sha") == sha' in run
    guard = yaml.safe_dump(steps["Verify commit is on master and CI passed"])
    assert "GH_TOKEN: ${{ github.token }}" in guard

    assert steps["Install Node"]["uses"] == "actions/setup-node@v7.2.0"
    assert steps["Install locked client dependencies"]["run"] == "npm ci"
    assert steps["Install locked client dependencies"]["working-directory"] == "demo"
    assert steps["Check"]["run"] == "npm test"
    assert steps["Build"]["run"] == "npm run build"

    package = steps["Package sealed demo artifact"]
    assert package["id"] == "package"
    assert "python3 ops/react-artifact.py pack" in package["run"]
    assert '--dist demo/dist' in package["run"]
    assert '--sha "$SHA"' in package["run"]
    assert '--output-dir "$RUNNER_TEMP/react-artifact"' in package["run"]
    assert '--github-output "$GITHUB_OUTPUT"' in package["run"]
    assert '--node-version "$(node --version)"' in package["run"]
    assert '--npm-version "$(npm --version)"' in package["run"]

    upload = steps["Upload sealed demo artifact"]
    assert upload["uses"] == "actions/upload-artifact@v4.6.2"
    assert upload["with"]["name"] == "react-artifact-${{ inputs.sha }}"
    assert upload["with"]["path"] == "${{ runner.temp }}/react-artifact/"
    assert upload["with"]["if-no-files-found"] == "error"

    assert PACKAGE["outputs"]["sha"] == "${{ inputs.sha }}"
    assert PACKAGE["outputs"]["archive_sha256"] == "${{ steps.package.outputs.sha256 }}"
    assert PACKAGE["outputs"]["archive_bytes"] == "${{ steps.package.outputs.bytes }}"


def test_verify_job_consumes_the_artifact_without_rebuilding_it():
    assert VERIFY["needs"] == "package"
    steps = _steps(VERIFY)
    checkout = steps["Check out exact packaged commit"]
    assert checkout["uses"] == "actions/checkout@v7.0.1"
    assert checkout["with"]["ref"] == "${{ inputs.sha }}"
    assert checkout["with"]["persist-credentials"] is False

    download = steps["Download sealed demo artifact"]
    assert download["uses"] == "actions/download-artifact@v4.3.0"
    assert download["with"]["name"] == "react-artifact-${{ inputs.sha }}"
    assert download["with"]["path"] == "${{ runner.temp }}/react-artifact"

    verify = steps["Verify artifact integrity and provenance"]["run"]
    assert "python3 ops/react-artifact.py verify" in verify
    assert '--archive "$RUNNER_TEMP/react-artifact/react-artifact.tar.gz"' in verify
    assert '--sha "${{ inputs.sha }}"' in verify
    assert '--checksum "${{ needs.package.outputs.archive_sha256 }}"' in verify
    assert '--bytes "${{ needs.package.outputs.archive_bytes }}"' in verify

    run = _commands(VERIFY)
    assert "npm " not in run
    assert "npm ci" not in run
    assert "npm run build" not in run
    assert not any(
        step.get("uses", "").startswith("actions/setup-node@")
        for step in VERIFY["steps"]
    )
    assert "secrets." not in yaml.safe_dump(VERIFY)


def test_every_action_is_pinned_and_every_script_parses():
    for job in WORKFLOW["jobs"].values():
        for step in job["steps"]:
            if "uses" in step:
                _, version = step["uses"].split("@")
                assert version.count(".") == 2, step["uses"]
            if "run" in step:
                subprocess.run(["bash", "-n"], input=step["run"], text=True, check=True)
                if "<<'PY'\n" in step["run"]:
                    body = step["run"].split("<<'PY'\n", 1)[1].split("\nPY", 1)[0]
                    compile(body, step["name"], "exec")


def test_automatic_verification_failure_rolls_back_the_previous_demo_pointer():
    steps = _steps(DELIVER)
    rollback = steps["Roll back previous demo on automatic verification failure"]
    assert rollback["id"] == "rollback"
    assert rollback["if"] == "${{ steps.verify.outcome == 'failure' && inputs.previous_sha != '' }}"
    assert rollback["env"]["PREVIOUS_SHA"] == "${{ inputs.previous_sha }}"
    assert rollback["env"]["DEPLOY_SSH_KEY"] == "${{ secrets.DEPLOY_SSH_KEY }}"
    assert rollback["env"]["DEPLOY_KNOWN_HOSTS"] == "${{ secrets.DEPLOY_KNOWN_HOSTS }}"
    run = rollback["run"]
    assert "^[0-9a-f]{40}$" in run
    assert "timeout --signal=TERM --kill-after=20s 120" in run
    assert '"rollback $PREVIOUS_SHA"' in run
    assert "-o StrictHostKeyChecking=yes" in run
    assert "trap cleanup EXIT" in run
    assert "rollback_exit_code=$rc" in run


def test_successful_demo_release_uploads_demo_state_artifact():
    steps = _steps(DELIVER)
    write = steps["Write demo release state"]
    upload = steps["Upload demo release state artifact"]
    assert write["if"] == "${{ steps.verify.outcome == 'success' }}"
    assert "ops/release-selection.py write-state" in write["run"]
    assert "--component demo" in write["run"]
    assert "--sha '${{ inputs.sha }}'" in write["run"]
    assert upload["if"] == "${{ steps.verify.outcome == 'success' }}"
    assert upload["uses"] == "actions/upload-artifact@v4.6.2"
    assert upload["with"]["name"] == "release-state-demo"
    assert upload["with"]["path"] == "${{ runner.temp }}/demo-release-state.json"
    assert upload["with"]["if-no-files-found"] == "error"
    assert upload["with"]["retention-days"] == 90


def test_demo_release_report_records_previous_sha_and_automatic_rollback():
    report = _steps(DELIVER)["Report release"]
    for env_name in ("PREVIOUS_SHA", "ROLLBACK_OUTCOME", "ROLLBACK_EXIT_CODE"):
        assert env_name in report["env"]
    body = report["run"].split("<<'PY'\n", 1)[1].split("\nPY", 1)[0]
    assert "Previous demo SHA" in body
    assert "Automatic rollback: previous demo restored" in body
    assert "Automatic rollback: failed" in body
    assert "Automatic rollback: not needed" in body
