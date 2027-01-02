"""Offline direct and demo API checks for the bounded Math question path."""

from __future__ import annotations

import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from app.api.demo.session import get_demo_tester_service
from app.api.math_tutor_common import answer_question
from app.core.config import Settings, get_settings
from app.core.llm import (
    LLMErrorCategory,
    LLMProviderError,
    LLMRequest,
    LLMResult,
    LLMUsage,
)
from app.main import create_app
from app.models.demo_tester import DemoTester
from app.services.demo_testers import create_session_token
from app.services.math_tutor_engine import ExerciseView, GeneratedExercise, parse_equation
from app.services.math_tutor_questions import (
    EXPLANATION_TEMPLATES,
    FALLBACK_TEMPLATE,
    OFF_TOPIC_TEMPLATE,
    QUESTIONS_PER_MINUTE_PER_TESTER,
    REFUSE_ANSWER_TEMPLATE,
    MathTutorQuestions,
)
from app.services.math_tutor_sessions import MathTutorSessions, SessionConflict

KEY = "unit-test-key"
DEMO_ORIGIN = "https://testserver"
DEMO_SECRET = "demo-session-secret-of-the-test-32"
CONCEPT_QUESTION = "Почему нужно делить обе части равенства?"
EQUATION = "2x + 4 = 16"
DIRECT_PATH = "/api/v1/math-tutor/sessions"
DEMO_PATH = "/api/demo/v1/math-tutor/sessions"
_DEFAULT_USAGE = LLMUsage(input_tokens=10, output_tokens=5)


def _exercise() -> GeneratedExercise:
    exercise = GeneratedExercise(ExerciseView("standard", EQUATION), parse_equation(EQUATION))
    return exercise


class _Clock:
    def __init__(self, start: float = 1000.0) -> None:
        self.value = start

    def __call__(self) -> float:
        return self.value

    def advance(self, seconds: float) -> None:
        self.value += seconds


class _ScriptedProvider:
    def __init__(self, outcomes: list[LLMResult | LLMErrorCategory]) -> None:
        self._outcomes = list(outcomes)
        self.requests: list[LLMRequest] = []

    def generate(self, request: LLMRequest) -> LLMResult:
        self.requests.append(request)
        if not self._outcomes:
            raise LLMProviderError(LLMErrorCategory.UNAVAILABLE)
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, LLMErrorCategory):
            raise LLMProviderError(outcome)
        return outcome

    def close(self) -> None:
        pass


class _RecordingFactory:
    def __init__(self, outcomes: list[LLMResult | LLMErrorCategory]) -> None:
        self.provider = _ScriptedProvider(outcomes)

    def __call__(self, settings: Settings) -> _ScriptedProvider:
        return self.provider


class _BlockingFactory:
    def __init__(self) -> None:
        self.entered = threading.Event()
        self.release = threading.Event()

    def __call__(self, settings: Settings) -> _BlockingFactory:
        return self

    def generate(self, request: LLMRequest) -> LLMResult:
        self.entered.set()
        self.release.wait(timeout=3)
        return _final("equality")

    def close(self) -> None:
        pass


def _final(
    intent: str = "equality",
    *,
    usage: LLMUsage | None = _DEFAULT_USAGE,
) -> LLMResult:
    return LLMResult(
        content='{"intent":"' + intent + '"}',
        provider="fake",
        duration_ms=1,
        usage=usage,
    )


def _settings(*, llm_enabled: bool = True) -> Settings:
    return Settings(
        _env_file=None,
        api_key=KEY,
        math_tutor_enabled=True,
        llm_enabled=llm_enabled,
        llm_api_key="fake-llm-key",
        llm_model="fake-model",
        llm_timeout_seconds=30.0,
        llm_max_output_tokens=2000,
        llm_temperature=0.2,
    )


class _DirectQuestionCase(unittest.TestCase):
    def setUp(self) -> None:
        generator = patch(
            "app.services.math_tutor_sessions.generate_exercise",
            return_value=_exercise(),
        )
        generator.start()
        self.addCleanup(generator.stop)
        self.clock = _Clock()

    def _client(
        self,
        factory: _RecordingFactory,
        settings: Settings | None = None,
    ) -> tuple[TestClient, MathTutorQuestions, str, dict[str, str]]:
        application = create_app()
        application.dependency_overrides[get_settings] = lambda: settings or _settings()
        questions = MathTutorQuestions(factory, clock=self.clock)
        application.state.math_tutor_questions = questions
        client = TestClient(application, raise_server_exceptions=False)
        self.addCleanup(client.close)
        created = client.post(DIRECT_PATH, json={}, headers={"X-API-Key": KEY})
        self.assertEqual(created.status_code, 201, created.text)
        body = created.json()
        headers = {
            "X-API-Key": KEY,
            "X-Math-Session-Token": body["session_token"],
        }
        return client, questions, body["session"]["id"], headers

    def _message(
        self,
        client: TestClient,
        session_id: str,
        headers: dict[str, str],
        body: dict[str, object],
    ):
        return client.post(
            f"{DIRECT_PATH}/{session_id}/messages",
            json=body,
            headers=headers,
        )

    def test_concept_explanation_accounts_once_and_keeps_steps_and_hints_working(self) -> None:
        factory = _RecordingFactory([_final("equality")])
        client, _, session_id, headers = self._client(factory)
        response = self._message(
            client,
            session_id,
            headers,
            {
                "type": "question",
                "text": CONCEPT_QUESTION,
                "expected_revision": 0,
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        body = response.json()["session"]
        feedback = body["last_feedback"]
        self.assertEqual(
            (feedback["code"], feedback["message"], feedback["degraded"]),
            ("explanation", EXPLANATION_TEMPLATES["equality"], False),
        )
        self.assertEqual(
            (
                body["revision"],
                body["remaining_messages"],
                body["current_equation"],
                body["hint_level"],
            ),
            (1, 39, EQUATION, 0),
        )
        self.assertNotIn(CONCEPT_QUESTION, response.text)
        self.assertEqual(len(factory.provider.requests), 1)

        step = self._message(
            client,
            session_id,
            headers,
            {"type": "step", "text": "4x = 24", "expected_revision": 1},
        )
        self.assertEqual(step.status_code, 200, step.text)
        self.assertEqual(step.json()["session"]["last_feedback"]["code"], "accepted")
        hint = self._message(
            client,
            session_id,
            headers,
            {"type": "hint", "expected_revision": 2},
        )
        self.assertEqual(hint.status_code, 200, hint.text)
        self.assertEqual(hint.json()["session"]["last_feedback"]["code"], "hint")

    def test_local_refusal_and_reviewed_intent_codes(self) -> None:
        factory = _RecordingFactory(
            [
                _final("ask_hint"),
                _final("ask_hint"),
                _final("ask_hint"),
                _final("refuse_answer"),
                _final("off_topic"),
            ]
        )
        client, _, session_id, headers = self._client(factory)
        local = self._message(
            client,
            session_id,
            headers,
            {"type": "question", "text": "Какой ответ?", "expected_revision": 0},
        )
        self.assertEqual(local.status_code, 200, local.text)
        self.assertEqual(
            (
                local.json()["session"]["last_feedback"]["code"],
                local.json()["session"]["last_feedback"]["message"],
                local.json()["session"]["last_feedback"]["degraded"],
            ),
            ("refuse_answer", REFUSE_ANSWER_TEMPLATE, False),
        )
        self.assertEqual(local.json()["session"]["revision"], 1)
        self.assertEqual(len(factory.provider.requests), 0)

        expected = (
            (1, "hint", 1, False),
            (2, "hint", 2, False),
            (3, "hint", 2, False),
            (4, "refuse_answer", 2, False),
            (5, "off_topic", 2, False),
        )
        for revision, code, hint_level, degraded in expected:
            response = self._message(
                client,
                session_id,
                headers,
                {
                    "type": "question",
                    "text": CONCEPT_QUESTION,
                    "expected_revision": revision,
                },
            )
            self.assertEqual(response.status_code, 200, response.text)
            session = response.json()["session"]
            feedback = session["last_feedback"]
            self.assertEqual(
                (feedback["code"], feedback["degraded"], session["hint_level"]),
                (code, degraded, hint_level),
            )
            self.assertEqual(session["revision"], revision + 1)
            self.assertNotIn(CONCEPT_QUESTION, response.text)
            for raw in (
                "ask_hint",
                "refuse_answer",
                "off_topic",
                '{"intent"',
            ):
                self.assertNotIn(raw, feedback["message"])
        self.assertEqual(feedback["message"], OFF_TOPIC_TEMPLATE)
        self.assertEqual(len(factory.provider.requests), 5)

    def test_operation_choice_intents_return_reviewed_explanations(self) -> None:
        factory = _RecordingFactory(
            [
                _final("multiply_both_sides"),
                _final("divide_both_sides"),
                _final("move_term"),
            ]
        )
        client, _, session_id, headers = self._client(factory)
        cases = (
            ("multiply_both_sides", "Стоит ли умножить обе части на 4?"),
            ("divide_both_sides", "Можно ли разделить обе части на 2?"),
            ("move_term", "Стоит ли перенести слагаемое?"),
        )
        for revision, (intent, question) in enumerate(cases):
            response = self._message(
                client,
                session_id,
                headers,
                {"type": "question", "text": question, "expected_revision": revision},
            )
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.headers["cache-control"], "no-store")
            payload = response.json()
            self.assertEqual(set(payload), {"session"})
            session = payload["session"]
            feedback = session["last_feedback"]
            self.assertEqual(set(feedback), {"code", "message", "degraded"})
            self.assertEqual(
                (feedback["code"], feedback["message"], feedback["degraded"]),
                ("explanation", EXPLANATION_TEMPLATES[intent], False),
            )
            self.assertNotIn(question, response.text)
            self.assertNotIn(intent, feedback["message"])
            self.assertEqual(session["revision"], revision + 1)
            self.assertEqual(session["remaining_messages"], 40 - (revision + 1))
            self.assertEqual(session["current_equation"], EQUATION)
            self.assertEqual(session["hint_level"], 0)
        self.assertEqual(len(factory.provider.requests), 3)
        for request in factory.provider.requests:
            self.assertIn(
                "Признаки уравнения: дроби=нет; скобки=нет; x с обеих сторон=нет; минус=нет",
                request.user_prompt,
            )
            self.assertNotIn("2x", request.user_prompt)
            self.assertNotIn("16", request.user_prompt)

    def test_question_rate_limit_returns_429_without_consuming_turn_or_reservation(self) -> None:
        factory = _RecordingFactory(
            [_final("equality") for _ in range(QUESTIONS_PER_MINUTE_PER_TESTER + 1)]
        )
        client, _, session_id, headers = self._client(factory)
        for revision in range(QUESTIONS_PER_MINUTE_PER_TESTER):
            response = self._message(
                client,
                session_id,
                headers,
                {
                    "type": "question",
                    "text": CONCEPT_QUESTION,
                    "expected_revision": revision,
                },
            )
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(response.json()["session"]["revision"], revision + 1)
        before = len(factory.provider.requests)
        blocked = self._message(
            client,
            session_id,
            headers,
            {
                "type": "question",
                "text": CONCEPT_QUESTION,
                "expected_revision": QUESTIONS_PER_MINUTE_PER_TESTER,
            },
        )
        self.assertEqual(blocked.status_code, 429, blocked.text)
        self.assertEqual(blocked.headers["cache-control"], "no-store")
        error = blocked.json()["error"]
        self.assertEqual(error["code"], "http_error")
        self.assertIn("Question rate limit", error["message"])
        self.assertEqual(len(factory.provider.requests), before)
        self.assertNotIn(CONCEPT_QUESTION, blocked.text)

        read = client.get(f"{DIRECT_PATH}/{session_id}", headers=headers)
        self.assertEqual(read.status_code, 200, read.text)
        self.assertEqual(read.json()["session"]["revision"], 10)
        self.assertEqual(read.json()["session"]["remaining_messages"], 30)
        hint = self._message(
            client,
            session_id,
            headers,
            {"type": "hint", "expected_revision": 10},
        )
        self.assertEqual(hint.status_code, 200, hint.text)
        self.assertEqual(hint.json()["session"]["revision"], 11)
        self.assertEqual(hint.json()["session"]["last_feedback"]["code"], "hint")

    def test_authorization_and_revision_validation_precede_rate_admission(self) -> None:
        factory = _RecordingFactory([_final("equality")])
        client, questions, session_id, headers = self._client(factory)
        unauthorized = client.post(
            f"{DIRECT_PATH}/{session_id}/messages",
            json={
                "type": "question",
                "text": CONCEPT_QUESTION,
                "expected_revision": 0,
            },
            headers={"X-API-Key": KEY, "X-Math-Session-Token": "wrong"},
        )
        self.assertEqual(unauthorized.status_code, 404)
        stale = self._message(
            client,
            session_id,
            headers,
            {"type": "question", "text": CONCEPT_QUESTION, "expected_revision": 4},
        )
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(len(questions._rate_windows), 0)
        self.assertEqual(len(factory.provider.requests), 0)
        valid = self._message(
            client,
            session_id,
            headers,
            {"type": "question", "text": CONCEPT_QUESTION, "expected_revision": 0},
        )
        self.assertEqual(valid.status_code, 200, valid.text)

    def test_disabled_provider_returns_degraded_fallback_and_keeps_hints(self) -> None:
        factory = _RecordingFactory([_final("equality")])
        client, _, session_id, headers = self._client(
            factory, settings=_settings(llm_enabled=False)
        )
        response = self._message(
            client,
            session_id,
            headers,
            {"type": "question", "text": CONCEPT_QUESTION, "expected_revision": 0},
        )
        self.assertEqual(response.status_code, 200, response.text)
        feedback = response.json()["session"]["last_feedback"]
        self.assertEqual(
            (feedback["code"], feedback["message"], feedback["degraded"]),
            ("fallback", FALLBACK_TEMPLATE, True),
        )
        self.assertEqual(response.json()["session"]["revision"], 1)
        self.assertEqual(len(factory.provider.requests), 0)
        hint = self._message(
            client,
            session_id,
            headers,
            {"type": "hint", "expected_revision": 1},
        )
        self.assertEqual(hint.status_code, 200, hint.text)
        self.assertEqual(hint.json()["session"]["last_feedback"]["code"], "hint")

    def test_provider_failure_degrades_without_retry_and_accounts_one_turn(self) -> None:
        factory = _RecordingFactory([LLMErrorCategory.TIMEOUT, _final("equality")])
        client, _, session_id, headers = self._client(factory)
        response = self._message(
            client,
            session_id,
            headers,
            {"type": "question", "text": CONCEPT_QUESTION, "expected_revision": 0},
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()["session"]
        self.assertEqual(
            (body["last_feedback"]["code"], body["last_feedback"]["degraded"]),
            ("fallback", True),
        )
        self.assertEqual((body["revision"], body["remaining_messages"]), (1, 39))
        self.assertEqual(len(factory.provider.requests), 1)
        step = self._message(
            client,
            session_id,
            headers,
            {"type": "step", "text": "4x = 24", "expected_revision": 1},
        )
        self.assertEqual(step.status_code, 200, step.text)
        self.assertEqual(step.json()["session"]["last_feedback"]["code"], "accepted")


class _Testers:
    def __init__(self) -> None:
        self.rows = {
            "alice": DemoTester(
                id=uuid4(),
                username="alice",
                secret="unused",
                expires_at=datetime.now(UTC) + timedelta(days=1),
                suspended_at=None,
                revoked_at=None,
            )
        }

    def get_tester(self, username: str) -> DemoTester | None:
        return self.rows.get(username)


class DemoQuestionApiTests(unittest.TestCase):
    def test_demo_concept_question_uses_verified_tester_identity(self) -> None:
        generator = patch(
            "app.services.math_tutor_sessions.generate_exercise",
            return_value=_exercise(),
        )
        generator.start()
        self.addCleanup(generator.stop)
        testers = _Testers()
        settings = Settings(
            _env_file=None,
            api_key=KEY,
            math_tutor_enabled=True,
            llm_enabled=True,
            llm_api_key="fake-llm-key",
            llm_model="fake-model",
            llm_timeout_seconds=30.0,
            llm_max_output_tokens=2000,
            llm_temperature=0.2,
            demo_session_secret=DEMO_SECRET,
            math_tutor_demo_allowed_origin=DEMO_ORIGIN,
        )
        factory = _RecordingFactory([_final("equality")])
        questions = MathTutorQuestions(factory, clock=_Clock())
        application = create_app()
        application.dependency_overrides[get_settings] = lambda: settings
        application.dependency_overrides[get_demo_tester_service] = lambda: testers
        application.state.math_tutor_questions = questions
        client = TestClient(application, base_url=DEMO_ORIGIN, raise_server_exceptions=False)
        self.addCleanup(client.close)
        base_headers = {
            "X-API-Key": KEY,
            "Cookie": f"demo_session={create_session_token('alice', DEMO_SECRET)}",
            "Origin": DEMO_ORIGIN,
        }
        created = client.post(DEMO_PATH, json={}, headers=base_headers)
        self.assertEqual(created.status_code, 201, created.text)
        body = created.json()
        headers = base_headers | {"X-Math-Session-Token": body["session_token"]}
        response = client.post(
            f"{DEMO_PATH}/{body['session']['id']}/messages",
            json={
                "type": "question",
                "text": CONCEPT_QUESTION,
                "expected_revision": 0,
            },
            headers=headers,
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        session = response.json()["session"]
        self.assertEqual(
            (
                session["last_feedback"]["code"],
                session["last_feedback"]["degraded"],
                session["revision"],
            ),
            ("explanation", False, 1),
        )
        self.assertNotIn(CONCEPT_QUESTION, response.text)
        self.assertEqual(list(questions._rate_windows), [f"demo:{testers.rows['alice'].id}"])

    def test_demo_operation_choice_intent_uses_reviewed_template_and_safe_prompt(self) -> None:
        generator = patch(
            "app.services.math_tutor_sessions.generate_exercise",
            return_value=_exercise(),
        )
        generator.start()
        self.addCleanup(generator.stop)
        testers = _Testers()
        settings = Settings(
            _env_file=None,
            api_key=KEY,
            math_tutor_enabled=True,
            llm_enabled=True,
            llm_api_key="fake-llm-key",
            llm_model="fake-model",
            llm_timeout_seconds=30.0,
            llm_max_output_tokens=2000,
            llm_temperature=0.2,
            demo_session_secret=DEMO_SECRET,
            math_tutor_demo_allowed_origin=DEMO_ORIGIN,
        )
        factory = _RecordingFactory([_final("move_term")])
        questions = MathTutorQuestions(factory, clock=_Clock())
        application = create_app()
        application.dependency_overrides[get_settings] = lambda: settings
        application.dependency_overrides[get_demo_tester_service] = lambda: testers
        application.state.math_tutor_questions = questions
        client = TestClient(application, base_url=DEMO_ORIGIN, raise_server_exceptions=False)
        self.addCleanup(client.close)
        base_headers = {
            "X-API-Key": KEY,
            "Cookie": f"demo_session={create_session_token('alice', DEMO_SECRET)}",
            "Origin": DEMO_ORIGIN,
        }
        created = client.post(DEMO_PATH, json={}, headers=base_headers)
        self.assertEqual(created.status_code, 201, created.text)
        body = created.json()
        headers = base_headers | {"X-Math-Session-Token": body["session_token"]}
        question = "Стоит ли перенести слагаемое?"
        response = client.post(
            f"{DEMO_PATH}/{body['session']['id']}/messages",
            json={"type": "question", "text": question, "expected_revision": 0},
            headers=headers,
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["cache-control"], "no-store")
        payload = response.json()
        self.assertEqual(set(payload), {"session"})
        session = payload["session"]
        self.assertEqual(
            (
                session["last_feedback"]["code"],
                session["last_feedback"]["message"],
                session["last_feedback"]["degraded"],
            ),
            ("explanation", EXPLANATION_TEMPLATES["move_term"], False),
        )
        self.assertNotIn(question, response.text)
        self.assertEqual(len(factory.provider.requests), 1)
        prompt = factory.provider.requests[0].user_prompt
        self.assertIn(
            "Признаки уравнения: дроби=нет; скобки=нет; x с обеих сторон=нет; минус=нет",
            prompt,
        )
        self.assertNotIn("2x", prompt)


class QuestionReservationConcurrencyTests(unittest.TestCase):
    def test_provider_call_holds_no_store_lock_and_reserved_session_conflicts(self) -> None:
        generator = patch(
            "app.services.math_tutor_sessions.generate_exercise",
            return_value=_exercise(),
        )
        generator.start()
        self.addCleanup(generator.stop)
        factory = _BlockingFactory()
        store = MathTutorSessions(clock=lambda: 1000.0)
        questions = MathTutorQuestions(factory, clock=lambda: 1000.0)
        first = store.create()
        second = store.create()
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(
                answer_question,
                store,
                questions,
                first.session.id,
                first.token,
                audience="direct",
                owner=None,
                principal_id=str(first.session.id),
                expected_revision=0,
                text=CONCEPT_QUESTION,
                settings=_settings(),
            )
            self.assertTrue(factory.entered.wait(timeout=2))
            other = store.message(
                second.session.id,
                second.token,
                kind="hint",
                expected_revision=0,
            )
            self.assertEqual(other.last_feedback.code, "hint")
            with self.assertRaises(SessionConflict):
                store.message(
                    first.session.id,
                    first.token,
                    kind="hint",
                    expected_revision=0,
                )
            self.assertEqual(store.read(first.session.id, first.token).revision, 0)
            factory.release.set()
            snapshot = future.result(timeout=3)
        self.assertEqual(
            (snapshot.revision, snapshot.last_feedback.code),
            (1, "explanation"),
        )


if __name__ == "__main__":
    unittest.main()
