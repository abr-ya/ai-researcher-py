"""The pipeline contract, asserted from the workflow file.

Only GitHub can execute a workflow, so the rules a pull request depends on are checked
against `.github/workflows/ci.yml` itself: the triggers, the locked install, the lint step, the
suite and its disposable database, and the absence of a secret. A change that quietly drops
one of them fails here instead of on the first push.
"""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "ci.yml"
WORKFLOW_TEXT = WORKFLOW_PATH.read_text(encoding="utf-8")
WORKFLOW = yaml.safe_load(WORKFLOW_TEXT)

# YAML reads the bare key `on` as the boolean True.
TRIGGERS = WORKFLOW.get("on") or WORKFLOW.get(True)
JOB = WORKFLOW["jobs"]["checks"]
STEPS = JOB["steps"]


def _run_commands() -> list[str]:
    return [step["run"] for step in STEPS if "run" in step]


def _uses() -> list[str]:
    return [step["uses"] for step in STEPS if "uses" in step]


def test_the_pipeline_checks_pushes_and_pull_requests_to_master():
    assert TRIGGERS["push"]["branches"] == ["master"]
    assert TRIGGERS["pull_request"]["branches"] == ["master"]


def test_a_superseded_run_is_cancelled():
    assert WORKFLOW["concurrency"]["cancel-in-progress"] is True
    assert "github.ref" in WORKFLOW["concurrency"]["group"]


def test_the_token_is_read_only():
    assert WORKFLOW["permissions"] == {"contents": "read"}


def test_the_job_has_a_timeout():
    assert JOB["timeout-minutes"] > 0


def test_the_dependencies_come_from_the_lockfile():
    assert "uv sync --locked" in _run_commands()


def test_the_pipeline_lints():
    assert "uv run ruff check ." in _run_commands()


def test_the_suite_runs_against_the_service_database():
    test_steps = [step for step in STEPS if step.get("run") == "uv run pytest"]

    assert len(test_steps) == 1
    url = test_steps[0]["env"]["TEST_DATABASE_URL"]
    assert url.startswith("postgresql+psycopg://")
    assert "127.0.0.1:5433" in url


def test_the_service_is_the_image_of_the_local_suite():
    service = JOB["services"]["postgres"]

    assert service["image"] == "postgres:17-alpine"
    assert "5433:5432" in service["ports"]
    assert "pg_isready" in service["options"]


def _environment_names() -> set[str]:
    names: set[str] = set()
    for step in STEPS:
        names.update(step.get("env", {}) or {})
    names.update(JOB.get("env", {}) or {})
    return names


def test_the_pipeline_carries_no_secret_and_no_production_database():
    assert "secrets." not in WORKFLOW_TEXT
    assert "DATABASE_URL" not in _environment_names()
    assert "TEST_DATABASE_URL" in _environment_names()


def test_the_pipeline_does_not_deploy():
    assert "environment" not in JOB
    for command in _run_commands():
        lowered = command.lower()
        assert "docker compose up" not in lowered
        assert "ssh " not in lowered
        assert "deploy" not in lowered


def test_the_actions_are_pinned_to_exact_releases():
    for action in _uses():
        _, version = action.split("@")
        assert version.count(".") == 2, f"{action} is not pinned to an exact release"
