"""The pipeline contract, asserted from the workflow file.

Only GitHub can execute a workflow, so the rules a pull request depends on are checked
against `.github/workflows/ci.yml` itself. Any future workflow beside it must deploy only
the successful CI run for a push to master, from that run's exact head SHA.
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
DEMO_JOB = WORKFLOW["jobs"]["demo-client"]
DEMO_STEPS = DEMO_JOB["steps"]


def _demo_run_commands() -> list[str]:
    return [step["run"] for step in DEMO_STEPS if "run" in step]


def _demo_uses() -> list[str]:
    return [step["uses"] for step in DEMO_STEPS if "uses" in step]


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


def test_the_suite_runs_against_the_disposable_database():
    test_steps = [step for step in STEPS if step.get("run") == "uv run pytest"]

    assert len(test_steps) == 1
    url = test_steps[0]["env"]["TEST_DATABASE_URL"]
    assert url.startswith("postgresql+psycopg://")
    assert "127.0.0.1:5433" in url


def test_the_database_starts_in_a_step_with_fallback_and_cleanup():
    assert "services" not in JOB  # GitHub must not pull the image before our steps.
    start = next(step for step in STEPS if step["name"] == "Start disposable PostgreSQL")
    cleanup = next(step for step in STEPS if step["name"] == "Remove disposable PostgreSQL")
    test = next(step for step in STEPS if step["name"] == "Test")

    assert start["run"] == "bash ops/ci-postgres.sh"
    assert STEPS.index(start) < STEPS.index(test) < STEPS.index(cleanup)
    assert cleanup["if"] == "always()"
    assert cleanup["run"] == "docker rm -f ci-postgres >/dev/null 2>&1 || true"

    startup = (ROOT / "ops" / "ci-postgres.sh").read_text(encoding="utf-8")
    assert "public.ecr.aws/docker/library/postgres:17-alpine" in startup
    assert "fallback_image=postgres:17-alpine" in startup
    assert "--publish 127.0.0.1:5433:5432" in startup
    assert "pg_isready -U research -d research_test" in startup
    compose = yaml.safe_load((ROOT / "docker" / "compose.test.yml").read_text())
    assert compose["services"]["postgres"]["image"] == "postgres:17-alpine"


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
    for action in _uses() + _demo_uses():
        _, version = action.split("@")
        assert version.count(".") == 2, f"{action} is not pinned to an exact release"


def test_the_demo_client_job_installs_from_the_lockfile_and_needs_no_service():
    assert "services" not in DEMO_JOB
    assert DEMO_JOB["timeout-minutes"] > 0

    commands = _demo_run_commands()
    assert "npm ci" in commands
    assert "npm test" in commands
    assert "npm run build" in commands
    assert all(step.get("working-directory") == "demo" for step in DEMO_STEPS if "run" in step)


def test_the_demo_client_job_carries_no_secret():
    assert "secrets." not in yaml.safe_dump(DEMO_JOB)
    for step in DEMO_STEPS:
        assert "API_KEY" not in step.get("env", {}) or {}


def _release_workflows():
    for path in WORKFLOW_PATH.parent.glob("*.y*ml"):
        if path == WORKFLOW_PATH:
            continue
        source = path.read_text(encoding="utf-8")
        yield path, yaml.safe_load(source), source


def _workflow_run_workflows():
    for path, workflow, source in _release_workflows():
        triggers = workflow.get("on") or workflow.get(True)
        if "workflow_run" in triggers:
            yield path, workflow, source


def test_release_workflows_only_follow_completed_ci_runs():
    for path, workflow, _ in _workflow_run_workflows():
        triggers = workflow.get("on") or workflow.get(True)
        assert set(triggers) == {"workflow_run"}, path
        run = triggers["workflow_run"]
        assert run["workflows"] == [WORKFLOW["name"]], path
        assert run["types"] == ["completed"], path
        assert run["branches"] == ["master"], path


def test_manual_release_workflows_use_only_workflow_dispatch():
    for path, workflow, _ in _release_workflows():
        triggers = workflow.get("on") or workflow.get(True)
        if "workflow_run" in triggers:
            continue
        assert "workflow_dispatch" in triggers, path
        assert set(triggers) <= {"workflow_dispatch", "workflow_call"}, path


def test_every_release_job_gates_on_the_verified_master_push():
    for path, workflow, _ in _workflow_run_workflows():
        for name, job in workflow["jobs"].items():
            condition = job.get("if", "").strip()
            assert condition.startswith("${{") and condition.endswith("}}"), (path, name)
            clauses = {part.strip() for part in condition[3:-2].split("&&")}
            assert {
                "github.event.workflow_run.conclusion == 'success'",
                "github.event.workflow_run.event == 'push'",
                "github.event.workflow_run.head_branch == 'master'",
            } <= clauses, (path, name)
            assert all("||" not in clause for clause in clauses), (path, name)


def test_release_checkout_uses_only_the_checked_head_sha():
    for path, workflow, _ in _workflow_run_workflows():
        checkouts = [
            step
            for job in workflow["jobs"].values()
            for step in job.get("steps", [])
            if step.get("uses", "").startswith("actions/checkout@")
        ]
        assert checkouts, path
        for step in checkouts:
            assert step.get("with", {}).get("ref") == (
                "${{ github.event.workflow_run.head_sha }}"
            ), (path, step)


def test_release_jobs_keep_application_secrets_off_github():
    for path, workflow, source in _release_workflows():
        assert "DATABASE_URL" not in source, path
        assert "API_KEY" not in source, path
        for name, job in workflow["jobs"].items():
            if "secrets." in yaml.safe_dump(job):
                assert job.get("environment"), (path, name)
        # A top-level secret would reach jobs without an Environment gate.
        assert "secrets." not in yaml.safe_dump(
            {key: value for key, value in workflow.items() if key != "jobs"}
        ), path
