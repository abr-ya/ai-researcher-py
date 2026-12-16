"""Publishing must preserve the tested commit's identity and keep images public-safe."""

import subprocess
from copy import deepcopy
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
RELEASE = yaml.safe_load((ROOT / ".github/workflows/release.yml").read_text())
JOB = RELEASE["jobs"]["publish"]
STEPS = {step["id"]: step for step in JOB["steps"] if "id" in step}
RUNS = "\n".join(step["run"] for step in JOB["steps"] if "run" in step)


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
    checkout = next(
        step for step in workflow["jobs"]["publish"]["steps"]
        if step.get("uses", "").startswith("actions/checkout@")
    )
    assert checkout["with"]["ref"] == "${{ github.event.workflow_run.head_sha }}"


def test_release_is_gated_on_the_exact_successful_master_push():
    _assert_publish_gate(RELEASE)
    assert RELEASE["permissions"] == {}
    assert JOB["permissions"] == {"contents": "read", "packages": "write"}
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
    for step in JOB["steps"]:
        if "run" in step:
            subprocess.run(["bash", "-n"], input=step["run"], text=True, check=True)
