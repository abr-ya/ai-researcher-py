"""The container contract, asserted from the files that define it.

A build needs a Docker daemon and the suite must not, so the rules that would otherwise
regress silently are checked against the Dockerfile, the build context and the compose file:
the locked install, the non-root user, the secret-free context, the exec-form server and the
external database. The real build and run are verified manually and recorded in the change.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCKERFILE = (ROOT / "docker" / "Dockerfile").read_text(encoding="utf-8")
DOCKERIGNORE = (ROOT / ".dockerignore").read_text(encoding="utf-8")
COMPOSE = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
ENTRYPOINT = (ROOT / "docker" / "entrypoint.sh").read_text(encoding="utf-8")


def _directive(name: str) -> str | None:
    prefix = f"{name} "
    for line in DOCKERFILE.splitlines():
        if line.startswith(prefix):
            return line[len(prefix) :].strip()
    return None


def _ignore_patterns() -> set[str]:
    return {
        line.strip()
        for line in DOCKERIGNORE.splitlines()
        if line.strip() and not line.strip().startswith("#")
    }


def _service_names() -> set[str]:
    names: set[str] = set()
    in_services = False
    for line in COMPOSE.splitlines():
        if line.rstrip() == "services:":
            in_services = True
            continue
        if in_services and line and not line.startswith(" "):
            break
        if in_services and line.startswith("  ") and not line.startswith("    "):
            stripped = line.strip()
            if stripped.endswith(":"):
                names.add(stripped[:-1])
    return names


def test_the_image_installs_the_locked_dependencies():
    assert "uv sync --locked --no-dev" in DOCKERFILE


def test_the_build_context_excludes_secrets_and_local_state():
    patterns = _ignore_patterns()
    assert {".env", ".venv", ".git"} <= patterns
    assert not any(
        line.startswith("COPY . ") or line == "COPY . ."
        for line in DOCKERFILE.splitlines()
    )


def test_the_build_context_excludes_the_test_suite():
    assert "tests" in _ignore_patterns()


def test_the_container_runs_as_a_non_privileged_user():
    users = [
        line.split(None, 1)[1].strip()
        for line in DOCKERFILE.splitlines()
        if line.strip().startswith("USER ")
    ]

    assert users, "the Dockerfile must switch to the application user"
    assert users[-1] == "app"


def test_the_server_is_started_in_exec_form():
    command = _directive("CMD")

    assert command is not None, "the Dockerfile must declare CMD"
    assert command.startswith("["), "a shell-form CMD would swallow SIGTERM"
    argv = json.loads(command)
    assert argv[:2] == ["uvicorn", "app.main:app"]


def test_the_entrypoint_starts_the_server_without_migrating():
    code = "\n".join(
        line for line in ENTRYPOINT.splitlines() if not line.lstrip().startswith("#")
    )
    assert "alembic" not in code
    assert 'exec "$@"' in code
    assert 'DATABASE_URL is not set' in code


def test_the_stack_keeps_postgresql_external():
    assert _service_names() == {"api"}


def test_the_stack_requires_its_settings():
    assert "${DATABASE_URL:?" in COMPOSE
    assert "${API_KEY:?" in COMPOSE


def test_the_stack_publishes_only_on_the_loopback_interface():
    assert '"127.0.0.1:8000:8000"' in COMPOSE


def test_the_stack_restarts_and_stops_gracefully():
    assert "restart: unless-stopped" in COMPOSE
    assert "stop_grace_period: 30s" in COMPOSE
    assert "init: true" in COMPOSE
    assert "/health/ready" in COMPOSE
