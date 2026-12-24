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


def _steps(job: dict) -> dict[str, dict]:
    return {step["name"]: step for step in job["steps"]}


def _commands(job: dict) -> str:
    return "\n".join(step["run"] for step in job["steps"] if "run" in step)


def test_demo_release_is_manual_and_checks_only_the_exact_sha():
    assert set(TRIGGERS) == {"workflow_dispatch"}
    inputs = TRIGGERS["workflow_dispatch"]["inputs"]
    assert set(inputs) == {"sha"}
    assert inputs["sha"]["required"] is True
    assert inputs["sha"]["type"] == "string"

    assert WORKFLOW["permissions"] == {}
    for job in (PACKAGE, VERIFY):
        assert job["permissions"] == {"contents": "read", "actions": "read"}
        assert job["timeout-minutes"] > 0
    assert "secrets." not in SOURCE
    assert "DATABASE_URL" not in SOURCE
    assert "API_KEY" not in SOURCE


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
