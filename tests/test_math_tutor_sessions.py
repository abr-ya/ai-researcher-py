"""Offline session and REST checks, runnable without pytest's database fixture."""

import hashlib
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app
from app.services.math_tutor_engine import ExerciseView, GeneratedExercise, parse_equation
from app.services.math_tutor_sessions import (
    ABSOLUTE_SECONDS,
    IDLE_SECONDS,
    MAX_MESSAGES,
    MAX_SESSIONS,
    DemoSessionLimit,
    Feedback,
    MathTutorSessions,
    SessionCapacity,
    SessionConflict,
    SessionLimit,
    SessionNotFound,
)


def _exercise() -> GeneratedExercise:
    equation = "2x + 4 = 16"
    return GeneratedExercise(ExerciseView("standard", equation), parse_equation(equation))


class MathTutorStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.now = 1_800_000_000.0
        self.store = MathTutorSessions(clock=lambda: self.now)
        self.generator = patch(
            "app.services.math_tutor_sessions.generate_exercise", return_value=_exercise()
        )
        self.generator.start()
        self.addCleanup(self.generator.stop)

    def test_demo_tester_cap_and_global_capacity_are_distinct(self) -> None:
        owner = uuid4()
        other_owner = uuid4()
        with patch("app.services.math_tutor_sessions.MAX_SESSIONS", 5):
            for _ in range(3):
                self.store.create(audience="demo", owner=owner)
            with self.assertRaises(DemoSessionLimit):
                self.store.create(audience="demo", owner=owner)
            self.store.create(audience="demo", owner=other_owner)
            self.store.create()
            with self.assertRaises(SessionCapacity):
                self.store.create(audience="demo", owner=other_owner)
        self.assertEqual(len(self.store._records), 5)

    def test_token_owner_expiry_restart_and_capacity(self) -> None:
        owner = uuid4()
        created = self.store.create(audience="demo", owner=owner)
        record = self.store._records[created.session.id]
        self.assertGreaterEqual(len(created.token), 22)
        self.assertEqual(record.token_digest, hashlib.sha256(created.token.encode()).digest())
        self.assertNotIn(created.token, repr(record))
        for audience, other_owner, token in (
            ("direct", owner, created.token),
            ("demo", uuid4(), created.token),
            ("demo", owner, "wrong"),
            ("demo", owner, None),
        ):
            with self.assertRaises(SessionNotFound):
                self.store.read(created.session.id, token, audience=audience, owner=other_owner)
        self.assertEqual(
            self.store.read(
                created.session.id, created.token, audience="demo", owner=owner
            ).revision,
            0,
        )
        with self.assertRaises(SessionNotFound):
            MathTutorSessions(clock=lambda: self.now).read(
                created.session.id, created.token, audience="demo", owner=owner
            )
        self.now += IDLE_SECONDS
        with self.assertRaises(SessionNotFound):
            self.store.read(created.session.id, created.token, audience="demo", owner=owner)
        self.store.create()
        self.assertEqual(len(self.store._records), 1)
        for _ in range(MAX_SESSIONS - 1):
            self.store.create()
        with self.assertRaises(SessionCapacity):
            self.store.create()

    def test_absolute_lifetime_and_reads_do_not_extend_idle(self) -> None:
        created = self.store.create()
        self.now += IDLE_SECONDS - 1
        self.store.read(created.session.id, created.token)
        self.now += 1
        with self.assertRaises(SessionNotFound):
            self.store.read(created.session.id, created.token)
        created = self.store.create()
        created_at = self.now
        for _ in range(2):
            self.now += IDLE_SECONDS - 1
            self.store.message(
                created.session.id, created.token, kind="hint", expected_revision=_, text=None
            )
        self.assertEqual(
            self.store.read(created.session.id, created.token).expires_at.timestamp(),
            created_at + ABSOLUTE_SECONDS,
        )
        self.now = created_at + ABSOLUTE_SECONDS
        with self.assertRaises(SessionNotFound):
            self.store.read(created.session.id, created.token)

    def test_revision_budget_and_concurrent_mutations(self) -> None:
        created = self.store.create()
        sid, token = created.session.id, created.token
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self._try_hint(sid, token), range(2)))
        self.assertCountEqual(results, ["ok", "conflict"])
        self.assertEqual(self.store.read(sid, token).revision, 1)
        for revision in range(1, MAX_MESSAGES):
            self.store.message(
                sid, token, kind="hint", expected_revision=revision
            )
        self.assertEqual(self.store.read(sid, token).remaining_messages, 0)
        with self.assertRaises(SessionLimit):
            self.store.message(sid, token, kind="hint", expected_revision=MAX_MESSAGES)
        self.assertEqual(self.store.read(sid, token).revision, MAX_MESSAGES)

    def _try_hint(self, sid, token) -> str:
        try:
            self.store.message(sid, token, kind="hint", expected_revision=0)
            return "ok"
        except SessionConflict:
            return "conflict"

    def test_step_verdicts_hint_cap_and_private_question(self) -> None:
        created = self.store.create()
        sid, token = created.session.id, created.token
        cases = (
            ("2x = 20", "incorrect", "2x + 4 = 16"),
            ("bad private syntax", "unsupported", "2x + 4 = 16"),
            ("2x+4=16", "no_progress", "2x + 4 = 16"),
            ("4x = 24", "accepted", "4x = 24"),
        )
        for revision, (text, code, equation) in enumerate(cases):
            result = self.store.message(
                sid, token, kind="step", text=text, expected_revision=revision
            )
            self.assertEqual(result.last_feedback.code, code)
            self.assertEqual(result.current_equation, equation)
        hints = [
            self.store.message(sid, token, kind="hint", expected_revision=revision)
            for revision in range(4, 7)
        ]
        self.assertEqual([hint.hint_level for hint in hints], [1, 2, 2])
        self.assertNotEqual(hints[0].last_feedback.message, hints[1].last_feedback.message)
        self.assertNotEqual(hints[1].last_feedback.message, hints[2].last_feedback.message)
        reservation = self.store.begin_question(sid, token, expected_revision=7)
        self.assertEqual(
            (reservation.revision, reservation.level, reservation.hint_level),
            (7, "standard", 2),
        )
        with self.assertRaises(SessionConflict):
            self.store.message(sid, token, kind="hint", expected_revision=7)
        with self.assertRaises(SessionConflict):
            self.store.begin_question(sid, token, expected_revision=7)
        question = self.store.complete_question(
            sid,
            token,
            expected_revision=7,
            feedback=Feedback("explanation", "Равенство сохраняется.", False),
        )
        self.assertEqual(
            (
                question.last_feedback.code,
                question.last_feedback.degraded,
                question.revision,
                question.remaining_messages,
            ),
            ("explanation", False, 8, MAX_MESSAGES - 8),
        )
        self.assertNotIn("= 6", question.last_feedback.message)
        solved = self.store.message(sid, token, kind="step", text="x = 6", expected_revision=8)
        self.assertEqual((solved.status, solved.current_equation), ("solved", "x = 6"))
        with self.assertRaises(SessionConflict):
            self.store.message(sid, token, kind="hint", expected_revision=9)

    def test_question_reservation_cancel_cap_and_unstuck_session(self) -> None:
        created = self.store.create()
        sid, token = created.session.id, created.token
        reservation = self.store.begin_question(sid, token, expected_revision=0)
        self.assertEqual(
            (reservation.revision, reservation.level, reservation.hint_level), (0, "standard", 0)
        )
        self.store.cancel_question(sid, token, expected_revision=0)
        snapshot = self.store.read(sid, token)
        self.assertEqual(
            (snapshot.revision, snapshot.remaining_messages, snapshot.last_feedback),
            (0, MAX_MESSAGES, None),
        )
        hint = self.store.message(sid, token, kind="hint", expected_revision=0)
        self.assertEqual((hint.revision, hint.hint_level), (1, 1))
        self.store.begin_question(sid, token, expected_revision=1)
        completed = self.store.complete_question(
            sid,
            token,
            expected_revision=1,
            feedback=Feedback("hint", "Подсказка"),
            hint_level=2,
        )
        self.assertEqual(
            (completed.hint_level, completed.revision, completed.remaining_messages),
            (2, 2, MAX_MESSAGES - 2),
        )
        with self.assertRaises(SessionConflict):
            self.store.complete_question(
                sid, token, expected_revision=2, feedback=Feedback("hint", "Подсказка")
            )
        self.store.message(sid, token, kind="hint", expected_revision=2)


class MathTutorApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.environment = patch.dict(
            os.environ,
            {"API_KEY": "unit-test-key", "MATH_TUTOR_ENABLED": "true", "LLM_ENABLED": "false"},
        )
        self.environment.start()
        self.addCleanup(self.environment.stop)
        get_settings.cache_clear()
        self.addCleanup(get_settings.cache_clear)
        self.generator = patch(
            "app.services.math_tutor_sessions.generate_exercise", return_value=_exercise()
        )
        self.generator.start()
        self.addCleanup(self.generator.stop)
        self.client = TestClient(create_app(), raise_server_exceptions=False)
        self.addCleanup(self.client.close)
        self.key = {"X-API-Key": "unit-test-key"}

    def test_disabled_and_existing_routes(self) -> None:
        with patch.dict(os.environ, {"MATH_TUTOR_ENABLED": "false"}):
            get_settings.cache_clear()
            disabled = TestClient(create_app())
            response = disabled.post("/api/v1/math-tutor/sessions", json={}, headers=self.key)
            self.assertEqual(response.status_code, 404)
            self.assertEqual(response.headers["cache-control"], "no-store")
            self.assertEqual(disabled.get("/health").status_code, 200)
            self.assertEqual(disabled.get("/api/v1/research", headers={}).status_code, 401)
            self.assertEqual(
                disabled.post("/api/v1/movie-research", json={}, headers={}).status_code,
                401,
            )
            self.assertEqual(disabled.get("/api/demo/v1/session", headers={}).status_code, 401)
            disabled.close()
        get_settings.cache_clear()

    def test_direct_full_flow_errors_and_openapi(self) -> None:
        base = "/api/v1/math-tutor/sessions"
        create = self.client.post(base, json={}, headers=self.key)
        self.assertEqual(create.status_code, 201)
        self.assertEqual(create.headers["cache-control"], "no-store")
        body = create.json()
        self.assertEqual(body["session"]["revision"], 0)
        self.assertNotIn("root", body["session"])
        self.assertNotIn("_parsed", body["session"])
        sid, token = body["session"]["id"], body["session_token"]
        headers = self.key | {"X-Math-Session-Token": token}
        path = f"{base}/{sid}"
        self.assertEqual(self.client.get(path, headers=self.key).status_code, 404)
        self.assertEqual(self.client.get(path, headers=headers).json()["session"]["id"], sid)
        self.assertEqual(
            self.client.post(base, json={"root": 6}, headers=self.key).status_code, 422
        )
        self.assertEqual(self.client.post(base, json={}, headers={}).status_code, 401)
        actions = (
            ({"type": "step", "text": "2x=20", "expected_revision": 0}, "incorrect"),
            ({"type": "hint", "expected_revision": 1}, "hint"),
            ({"type": "step", "text": "4x=24", "expected_revision": 2}, "accepted"),
            ({"type": "question", "text": "private question", "expected_revision": 3}, "fallback"),
            ({"type": "step", "text": "x=6", "expected_revision": 4}, "solved"),
        )
        for message, code in actions:
            response = self.client.post(f"{path}/messages", json=message, headers=headers)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["session"]["last_feedback"]["code"], code)
            if code == "accepted":
                self.assertEqual(response.json()["session"]["hint_level"], 0)
                read_back = self.client.get(path, headers=headers)
                self.assertEqual(read_back.json()["session"]["current_equation"], "4x=24")
            self.assertEqual(response.headers["cache-control"], "no-store")
            self.assertNotIn("private question", response.text)
        self.assertEqual(
            self.client.get(path, headers=headers).json()["session"]["status"], "solved"
        )
        conflict = self.client.post(
            f"{path}/messages", json={"type": "hint", "expected_revision": 5}, headers=headers
        )
        self.assertEqual(
            (conflict.status_code, conflict.json()["error"]["code"]), (409, "http_error")
        )
        invalid = self.client.post(
            f"{path}/messages",
            json={"type": "hint", "text": "private", "expected_revision": 5},
            headers=headers,
        )
        self.assertEqual(invalid.status_code, 422)
        self.assertNotIn("private", invalid.text)
        self.assertEqual(invalid.headers["cache-control"], "no-store")
        paths = self.client.get("/openapi.json").json()["paths"]
        self.assertIn(base, paths)
        self.assertIn(f"{base}/{{session_id}}/messages", paths)

    def test_api_limit_capacity_and_strict_input(self) -> None:
        base = "/api/v1/math-tutor/sessions"
        create = self.client.post(base, json={}, headers=self.key)
        sid, token = create.json()["session"]["id"], create.json()["session_token"]
        headers = self.key | {"X-Math-Session-Token": token}
        path = f"{base}/{sid}/messages"
        invalid = self.client.post(
            path,
            json={"type": "question", "text": " " * 513, "expected_revision": 0},
            headers=headers,
        )
        self.assertEqual(invalid.status_code, 422)
        self.assertEqual(invalid.headers["cache-control"], "no-store")
        self.assertNotIn(" " * 513, invalid.text)
        for revision in range(MAX_MESSAGES):
            response = self.client.post(
                path, json={"type": "hint", "expected_revision": revision}, headers=headers
            )
            self.assertEqual(response.status_code, 200)
        limited = self.client.post(
            path, json={"type": "hint", "expected_revision": MAX_MESSAGES}, headers=headers
        )
        self.assertEqual(
            (limited.status_code, limited.json()["error"]["code"]), (429, "http_error")
        )
        for _ in range(MAX_SESSIONS - 1):
            self.client.post(base, json={}, headers=self.key)
        full = self.client.post(base, json={}, headers=self.key)
        self.assertEqual(full.status_code, 503)
        self.assertEqual(full.headers["cache-control"], "no-store")
