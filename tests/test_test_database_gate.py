"""The suite refuses to run without a test database.

The checks run pytest in a subprocess, because the gate fires during the configuration of a
run and cannot be observed from inside one.
"""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEST_DATABASE_VARIABLE = "TEST_DATABASE_URL"
CANARY_DATABASE_URL = "postgresql://canary:canary@127.0.0.1:1/canary"


def _run_pytest(extra_environment: dict[str, str]) -> subprocess.CompletedProcess[str]:
    """Run the collection of one test file without a test database."""
    environment = {
        name: value for name, value in os.environ.items() if name != TEST_DATABASE_VARIABLE
    }
    environment.update(extra_environment)

    return subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "--collect-only",
            "-q",
            "tests/test_health_integration.py",
        ],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def _assert_refused(completed: subprocess.CompletedProcess[str]) -> None:
    output = completed.stdout + completed.stderr
    assert completed.returncode == 4
    assert TEST_DATABASE_VARIABLE in output
    assert "is not set" in output
    assert "docker compose -f docker/compose.test.yml up -d" in output


def test_the_run_stops_before_collecting_without_the_test_database():
    _assert_refused(_run_pytest({}))


def test_the_run_ignores_a_configured_database():
    """A production connection string must not stand in for the test database."""
    _assert_refused(_run_pytest({"DATABASE_URL": CANARY_DATABASE_URL}))
