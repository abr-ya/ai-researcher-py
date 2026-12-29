"""Offline behavior checks for CI PostgreSQL image fallback and readiness."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "ops" / "ci-postgres.sh"


class CiPostgresStartTests(unittest.TestCase):
    def run_script(self, *, ecr_fails: bool, hub_fails: bool, health: str):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp = Path(temp_dir)
            docker = temp / "docker"
            docker.write_text(
                "#!/usr/bin/env bash\n"
                'printf "%s\\n" "$*" >> "$MOCK_DOCKER_LOG"\n'
                'case "$1" in\n'
                '  pull)\n'
                '    if [[ "$2" == public.ecr.aws/* && "$MOCK_ECR_FAIL" == 1 ]]; then exit 1; fi\n'
                '    if [[ "$2" == postgres:17-alpine && "$MOCK_HUB_FAIL" == 1 ]]; then\n'
                '      exit 1\n'
                '    fi\n'
                '    ;;\n'
                '  inspect)\n'
                '    if [[ "$MOCK_HEALTH" == starting,healthy ]]; then\n'
                '      if [[ -e "$MOCK_INSPECT_SEEN" ]]; then\n'
                '        printf "healthy\\n"\n'
                '      else\n'
                '        touch "$MOCK_INSPECT_SEEN"\n'
                '        printf "starting\\n"\n'
                '      fi\n'
                '    else\n'
                '      printf "%s\\n" "$MOCK_HEALTH"\n'
                '    fi\n'
                '    ;;\n'
                'esac\n',
                encoding="utf-8",
            )
            docker.chmod(0o755)
            sleep = temp / "sleep"
            sleep.write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
            sleep.chmod(0o755)
            log = temp / "docker.log"
            env = os.environ | {
                "PATH": f"{temp}:{os.environ['PATH']}",
                "MOCK_DOCKER_LOG": str(log),
                "MOCK_INSPECT_SEEN": str(temp / "inspect-seen"),
                "MOCK_ECR_FAIL": "1" if ecr_fails else "0",
                "MOCK_HUB_FAIL": "1" if hub_fails else "0",
                "MOCK_HEALTH": health,
            }
            result = subprocess.run(
                ["bash", str(SCRIPT)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
                timeout=10,
            )
            return result, log.read_text(encoding="utf-8").splitlines()

    def test_ecr_failure_uses_docker_hub_and_waits_for_health(self):
        result, calls = self.run_script(ecr_fails=True, hub_fails=False, health="starting,healthy")

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls[:2], [
            "pull public.ecr.aws/docker/library/postgres:17-alpine",
            "pull postgres:17-alpine",
        ])
        self.assertTrue(any("--publish 127.0.0.1:5433:5432" in call for call in calls))
        self.assertTrue(any(call.endswith(" postgres:17-alpine") for call in calls))
        self.assertEqual(sum(call.startswith("inspect ") for call in calls), 2)

    def test_both_registries_failing_never_starts_database(self):
        result, calls = self.run_script(ecr_fails=True, hub_fails=True, health="healthy")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(calls.count("pull postgres:17-alpine"), 3)
        self.assertFalse(any(call.startswith("run ") for call in calls))

    def test_unhealthy_database_fails_and_is_removed(self):
        result, calls = self.run_script(ecr_fails=False, hub_fails=False, health="unhealthy")

        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(calls[0], "pull public.ecr.aws/docker/library/postgres:17-alpine")
        self.assertTrue(any(call.startswith("inspect ") for call in calls))
        self.assertIn("rm -f ci-postgres", calls)
