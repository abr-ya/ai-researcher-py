"""Focused offline checks for the protected Math Tutor demo adapter."""

import unittest
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from app.api.demo.session import get_demo_tester_service
from app.core.config import Settings, get_settings
from app.main import create_app
from app.models.demo_tester import DemoTester
from app.services.demo_testers import create_session_token
from app.services.math_tutor_engine import ExerciseView, GeneratedExercise, parse_equation

PATH = "/api/demo/v1/math-tutor/sessions"
ORIGIN = "https://testserver"
KEY = "test-api-key"
SECRET = "demo-session-secret-of-the-test-32"


class _Testers:
    def __init__(self) -> None:
        self.rows = {
            name: DemoTester(
                id=uuid4(),
                username=name,
                secret="unused",
                expires_at=datetime.now(UTC) + timedelta(days=1),
                suspended_at=None,
                revoked_at=None,
            )
            for name in ("alice", "bob")
        }

    def get_tester(self, username: str) -> DemoTester | None:
        return self.rows.get(username)


class MathTutorDemoApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.testers = _Testers()
        settings = Settings(
            api_key=KEY,
            demo_session_secret=SECRET,
            math_tutor_enabled=True,
            math_tutor_demo_allowed_origin=ORIGIN,
        )
        application = create_app()
        application.dependency_overrides[get_settings] = lambda: settings
        application.dependency_overrides[get_demo_tester_service] = lambda: self.testers
        self.client = TestClient(
            application, base_url=ORIGIN, raise_server_exceptions=False
        )
        self.addCleanup(self.client.close)
        equation = "2x + 4 = 16"
        exercise = GeneratedExercise(ExerciseView("standard", equation), parse_equation(equation))
        generator = patch(
            "app.services.math_tutor_sessions.generate_exercise", return_value=exercise
        )
        generator.start()
        self.addCleanup(generator.stop)

    @staticmethod
    def _headers(name: str, *, origin: bool = True, token: str | None = None) -> dict:
        headers = {
            "X-API-Key": KEY,
            "Cookie": f"demo_session={create_session_token(name, SECRET)}",
        }
        if origin:
            headers["Origin"] = ORIGIN
        if token is not None:
            headers["X-Math-Session-Token"] = token
        return headers

    def test_origin_setting_accepts_explicit_dev_loopback(self) -> None:
        settings = Settings(
            app_env="development",
            math_tutor_demo_allowed_origin="http://127.0.0.1:8000",
        )
        self.assertEqual(
            settings.math_tutor_demo_allowed_origin, "http://127.0.0.1:8000"
        )

    def test_signed_cookie_create_read_step_hint_question(self) -> None:
        created = self.client.post(PATH, json={"level": "standard"}, headers=self._headers("alice"))
        self.assertEqual(created.status_code, 201, created.text)
        self.assertEqual(created.headers["cache-control"], "no-store")
        token = created.json()["session_token"]
        session_id = created.json()["session"]["id"]
        self.assertEqual(created.json()["session"]["revision"], 0)
        headers = self._headers("alice", token=token)
        read = self.client.get(f"{PATH}/{session_id}", headers=headers)
        self.assertEqual(read.status_code, 200, read.text)
        self.assertNotIn("session_token", read.json())
        for revision, body, code in (
            (0, {"type": "step", "text": "4x = 24"}, "accepted"),
            (1, {"type": "hint"}, "hint"),
            (2, {"type": "question", "text": "Почему?"}, "fallback"),
        ):
            response = self.client.post(
                f"{PATH}/{session_id}/messages",
                json={**body, "expected_revision": revision},
                headers=headers,
            )
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["session"]["revision"], revision + 1)
            self.assertEqual(response.json()["session"]["last_feedback"]["code"], code)
        self.assertTrue(response.json()["session"]["last_feedback"]["degraded"])

    def test_origin_and_foreign_owner_are_refused(self) -> None:
        missing_origin = self.client.post(
            PATH, json={}, headers=self._headers("alice", origin=False)
        )
        self.assertEqual(missing_origin.status_code, 400)
        self.assertEqual(missing_origin.headers["cache-control"], "no-store")
        self.assertEqual(len(self.client.app.state.math_tutor_sessions._records), 0)
        created = self.client.post(PATH, json={}, headers=self._headers("alice"))
        session_id = created.json()["session"]["id"]
        token = created.json()["session_token"]
        foreign = self.client.get(
            f"{PATH}/{session_id}", headers=self._headers("bob", token=token)
        )
        self.assertEqual(foreign.status_code, 404)
        self.assertEqual(foreign.headers["cache-control"], "no-store")
        no_key = self.client.get(
            f"{PATH}/{session_id}",
            headers={"Cookie": self._headers("alice")["Cookie"], "X-Math-Session-Token": token},
        )
        self.assertEqual(no_key.status_code, 401)
        no_cookie = self.client.get(
            f"{PATH}/{session_id}",
            headers={"X-API-Key": KEY, "X-Math-Session-Token": token},
        )
        self.assertEqual(no_cookie.status_code, 401)

    def test_suspension_and_tester_quota(self) -> None:
        self.testers.rows["alice"].suspended_at = datetime.now(UTC)
        suspended = self.client.post(PATH, json={}, headers=self._headers("alice"))
        self.assertEqual(suspended.status_code, 200, suspended.text)
        self.assertEqual(
            suspended.json(),
            {"status": "suspended", "notice": "Demo access is suspended"},
        )
        self.assertEqual(suspended.headers["cache-control"], "no-store")
        self.testers.rows["alice"].suspended_at = None
        for _ in range(3):
            created = self.client.post(PATH, json={}, headers=self._headers("alice"))
            self.assertEqual(created.status_code, 201, created.text)
        limited = self.client.post(PATH, json={}, headers=self._headers("alice"))
        self.assertEqual(limited.status_code, 429)
        self.assertEqual(limited.headers["cache-control"], "no-store")
        self.assertEqual(len(self.client.app.state.math_tutor_sessions._records), 3)


if __name__ == "__main__":
    unittest.main()
