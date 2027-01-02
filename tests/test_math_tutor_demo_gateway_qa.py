"""Expanded local QA for the protected Math Tutor demo gateway (ops-026)."""

from __future__ import annotations

import logging
import threading
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.api.demo.session import get_demo_tester_service
from app.api.math_tutor_common import answer_question
from app.core.config import Settings, get_settings
from app.core.database import get_session
from app.core.llm import LLMRequest, LLMResult, LLMUsage
from app.main import create_app
from app.models.demo_tester import DemoTester
from app.services.demo_testers import create_session_token
from app.services.math_tutor_engine import ExerciseView, GeneratedExercise, parse_equation
from app.services.math_tutor_questions import (
    QUESTIONS_PER_MINUTE_PER_TESTER,
    MathTutorQuestions,
)
from app.services.math_tutor_sessions import (
    IDLE_SECONDS,
    MAX_MESSAGES,
    DemoSessionLimit,
    MathTutorSessions,
    SessionCapacity,
    SessionConflict,
)

PATH = "/api/demo/v1/math-tutor/sessions"
SESSION_PATH = "/api/demo/v1/session"
ORIGIN = "https://testserver"
KEY = "qa-api-key"
SECRET = "qa-demo-session-secret-32-chars-minimum"
EQUATION = "2x + 4 = 16"


class _Clock:
    def __init__(self, start: float = 1000.0) -> None:
        self.value = start

    def __call__(self) -> float:
        return self.value

    def advance(self, seconds: float) -> None:
        self.value += seconds


class _Testers:
    def __init__(self) -> None:
        now = datetime.now(UTC)
        self.rows = {
            name: DemoTester(
                id=uuid4(),
                username=name,
                secret="unused",
                expires_at=now + timedelta(days=1),
                suspended_at=None,
                revoked_at=None,
            )
            for name in ("alice", "bob")
        }

    def get_tester(self, username: str) -> DemoTester | None:
        return self.rows.get(username)


def _exercise() -> GeneratedExercise:
    return GeneratedExercise(ExerciseView("standard", EQUATION), parse_equation(EQUATION))


def _settings(
    *,
    enabled: bool = True,
    origin: str = ORIGIN,
    app_env: str = "production",
    llm_enabled: bool = False,
) -> Settings:
    return Settings(
        _env_file=None,
        app_env=app_env,
        api_key=KEY,
        demo_session_secret=SECRET,
        math_tutor_enabled=enabled,
        math_tutor_demo_allowed_origin=origin,
        llm_enabled=llm_enabled,
        **(
            {
                "llm_api_key": "fake-llm-key",
                "llm_model": "fake-model",
                "llm_timeout_seconds": 30.0,
                "llm_max_output_tokens": 2000,
                "llm_temperature": 0.2,
            }
            if llm_enabled
            else {}
        ),
    )


class _FakeProvider:
    def __init__(self, content: str = '{"intent":"equality"}') -> None:
        self.content = content
        self.requests: list[LLMRequest] = []

    def generate(self, request: LLMRequest) -> LLMResult:
        self.requests.append(request)
        return LLMResult(
            content=self.content,
            provider="fake",
            duration_ms=1,
            usage=LLMUsage(input_tokens=1, output_tokens=1),
        )

    def close(self) -> None:
        pass


class _FakeFactory:
    def __init__(self, content: str = '{"intent":"equality"}') -> None:
        self.provider = _FakeProvider(content)

    def __call__(self, settings: Settings) -> _FakeProvider:
        return self.provider


class _BlockingFactory:
    def __init__(self) -> None:
        self.entered = threading.Event()
        self.release = threading.Event()
        self.calls = 0

    def __call__(self, settings: Settings) -> _BlockingFactory:
        return self

    def generate(self, request: LLMRequest) -> LLMResult:
        self.calls += 1
        self.entered.set()
        self.release.wait(timeout=3)
        return LLMResult(
            content='{"intent":"equality"}',
            provider="fake",
            duration_ms=1,
            usage=LLMUsage(input_tokens=1, output_tokens=1),
        )

    def close(self) -> None:
        pass


@dataclass
class QaHarness:
    app: FastAPI
    client: TestClient
    testers: _Testers
    clock: _Clock
    settings: Settings

    def headers(
        self,
        username: str,
        *,
        origin: str | None = ORIGIN,
        token: str | None = None,
        key: str | None = KEY,
    ) -> dict[str, str]:
        headers: dict[str, str] = {}
        if key is not None:
            headers["X-API-Key"] = key
        headers["Cookie"] = f"demo_session={create_session_token(username, SECRET)}"
        if origin is not None:
            headers["Origin"] = origin
        if token is not None:
            headers["X-Math-Session-Token"] = token
        return headers


@pytest.fixture(autouse=True)
def fixed_exercise(monkeypatch):
    monkeypatch.setattr(
        "app.services.math_tutor_sessions.generate_exercise",
        lambda level="standard": _exercise(),
    )


@pytest.fixture
def qa() -> Iterator[QaHarness]:
    testers = _Testers()
    clock = _Clock()
    settings = _settings()
    application = create_app()
    application.dependency_overrides[get_settings] = lambda: settings
    application.dependency_overrides[get_demo_tester_service] = lambda: testers
    application.state.math_tutor_sessions = MathTutorSessions(clock=clock)
    application.state.math_tutor_questions = MathTutorQuestions(clock=clock)
    with TestClient(
        application, base_url=ORIGIN, raise_server_exceptions=False
    ) as client:
        yield QaHarness(
            app=application,
            client=client,
            testers=testers,
            clock=clock,
            settings=settings,
        )


@pytest.fixture
def db_factory(test_engine):
    return sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)


def _add_tester(
    factory,
    username: str,
    *,
    secret: str = "tester-key",
    expires_at: datetime | None = None,
    suspended_at: datetime | None = None,
    revoked_at: datetime | None = None,
) -> DemoTester:
    with factory() as session:
        tester = DemoTester(
            username=username,
            secret=secret,
            expires_at=(
                expires_at
                if expires_at is not None
                else datetime.now(UTC) + timedelta(days=1)
            ),
            suspended_at=suspended_at,
            revoked_at=revoked_at,
        )
        session.add(tester)
        session.commit()
        return tester


def _db_app(
    factory,
    *,
    settings: Settings | None = None,
) -> FastAPI:
    application = create_app()
    application.dependency_overrides[get_settings] = lambda: settings or _settings()

    def test_session() -> Iterator[Session]:
        with factory() as session:
            try:
                yield session
            except Exception:
                session.rollback()
                raise

    application.dependency_overrides[get_session] = test_session
    return application


def _db_client(application: FastAPI) -> TestClient:
    return TestClient(application, base_url=ORIGIN, raise_server_exceptions=False)


def _sign_in(client: TestClient, username: str, secret: str = "tester-key"):
    return client.post(
        SESSION_PATH,
        json={"username": username, "secret": secret},
        headers={"X-API-Key": KEY},
    )


def _db_headers(
    *,
    token: str | None = None,
    origin: str | None = ORIGIN,
    key: str | None = KEY,
) -> dict[str, str]:
    headers: dict[str, str] = {}
    if key is not None:
        headers["X-API-Key"] = key
    if origin is not None:
        headers["Origin"] = origin
    if token is not None:
        headers["X-Math-Session-Token"] = token
    return headers


def _create_demo_session(qa: QaHarness, username: str = "alice"):
    response = qa.client.post(PATH, json={}, headers=qa.headers(username))
    assert response.status_code == 201, response.text
    body = response.json()
    return body["session"]["id"], body["session_token"], body


def test_fake_harness_preserves_happy_path_and_no_provider_call(qa: QaHarness) -> None:
    created = qa.client.post(
        PATH,
        json={"level": "standard"},
        headers=qa.headers("alice"),
    )
    assert created.status_code == 201, created.text
    assert created.headers["cache-control"] == "no-store"
    body = created.json()
    session_id = body["session"]["id"]
    token = body["session_token"]
    assert body["session"]["revision"] == 0

    read = qa.client.get(
        f"{PATH}/{session_id}", headers=qa.headers("alice", token=token)
    )
    assert read.status_code == 200, read.text
    assert read.headers["cache-control"] == "no-store"
    assert "session_token" not in read.json()

    for revision, payload, code in (
        (0, {"type": "step", "text": "4x = 24"}, "accepted"),
        (1, {"type": "hint"}, "hint"),
        (2, {"type": "question", "text": "Почему?"}, "fallback"),
    ):
        response = qa.client.post(
            f"{PATH}/{session_id}/messages",
            json={**payload, "expected_revision": revision},
            headers=qa.headers("alice", token=token),
        )
        assert response.status_code == 200, response.text
        assert response.headers["cache-control"] == "no-store"
        session = response.json()["session"]
        assert session["revision"] == revision + 1
        assert session["last_feedback"]["code"] == code
        if code == "fallback":
            assert session["last_feedback"]["degraded"] is True
    assert qa.testers.rows["alice"].id != qa.testers.rows["bob"].id


def test_real_tester_rows_support_two_signed_cookie_flows(db_factory) -> None:
    alice = _add_tester(db_factory, "alice", secret="alice-key")
    bob = _add_tester(db_factory, "bob", secret="bob-key")
    assert alice.id != bob.id

    application = _db_app(db_factory)
    with (
        _db_client(application) as alice_client,
        _db_client(application) as bob_client,
    ):
        alice_login = _sign_in(alice_client, "alice", "alice-key")
        bob_login = _sign_in(bob_client, "bob", "bob-key")
        assert alice_login.status_code == 200, alice_login.text
        assert bob_login.status_code == 200, bob_login.text

        created = alice_client.post(
            PATH,
            json={"level": "standard"},
            headers={"X-API-Key": KEY, "Origin": ORIGIN},
        )
        assert created.status_code == 201, created.text
        assert created.headers["cache-control"] == "no-store"
        body = created.json()
        assert body["session"]["level"] == "standard"
        session_id = body["session"]["id"]
        read = alice_client.get(
            f"{PATH}/{session_id}",
            headers={
                "X-API-Key": KEY,
                "X-Math-Session-Token": body["session_token"],
            },
        )
        assert read.status_code == 200, read.text
        assert read.headers["cache-control"] == "no-store"
        assert "session_token" not in read.json()

        hint = alice_client.post(
            f"{PATH}/{session_id}/messages",
            json={"type": "hint", "expected_revision": 0},
            headers={
                "X-API-Key": KEY,
                "Origin": ORIGIN,
                "X-Math-Session-Token": body["session_token"],
            },
        )
        assert hint.status_code == 200, hint.text
        assert hint.json()["session"]["last_feedback"]["code"] == "hint"
        assert hint.headers["cache-control"] == "no-store"

        bob_read = bob_client.get(
            f"{PATH}/{session_id}",
            headers={
                "X-API-Key": KEY,
                "X-Math-Session-Token": body["session_token"],
            },
        )
        assert bob_read.status_code == 404, bob_read.text
        assert bob_read.headers["cache-control"] == "no-store"


def test_two_tester_isolation_tokens_audience_and_gateway_guards(qa: QaHarness) -> None:
    session_id, token, _ = _create_demo_session(qa)
    not_found = {"error": {"code": "not_found", "message": "Session not found"}}
    denied = {
        "error": {
            "code": "unauthorized",
            "message": "Invalid or missing demo session",
        }
    }

    unauthorized_session_calls = (
        qa.client.get(
            f"{PATH}/{session_id}",
            headers=qa.headers("bob", token=token),
        ),
        qa.client.get(
            f"{PATH}/{session_id}",
            headers=qa.headers("alice", token="wrong-token"),
        ),
        qa.client.get(
            f"{PATH}/{session_id}",
            headers=qa.headers("alice"),
        ),
        qa.client.post(
            f"{PATH}/{session_id}/messages",
            json={"type": "hint", "expected_revision": 0},
            headers=qa.headers("bob", token=token),
        ),
        qa.client.post(
            f"{PATH}/{session_id}/messages",
            json={"type": "hint", "expected_revision": 0},
            headers=qa.headers("alice", token="wrong-token"),
        ),
        qa.client.post(
            f"{PATH}/{session_id}/messages",
            json={"type": "hint", "expected_revision": 0},
            headers=qa.headers("alice"),
        ),
    )
    for response in unauthorized_session_calls:
        assert response.status_code == 404, response.text
        assert response.json() == not_found
        assert response.headers["cache-control"] == "no-store"

    unchanged = qa.client.get(
        f"{PATH}/{session_id}", headers=qa.headers("alice", token=token)
    )
    assert unchanged.status_code == 200, unchanged.text
    assert unchanged.json()["session"]["revision"] == 0
    assert unchanged.json()["session"]["last_feedback"] is None

    for key in (None, "wrong-api-key"):
        for method, path, body in (
            ("post", PATH, {}),
            (
                "get",
                f"{PATH}/{session_id}",
                None,
            ),
            (
                "post",
                f"{PATH}/{session_id}/messages",
                {"type": "hint", "expected_revision": 0},
            ),
        ):
            headers = qa.headers("alice", token=token, key=key)
            request = getattr(qa.client, method)
            response = request(path, headers=headers) if body is None else request(
                path, json=body, headers=headers
            )
            assert response.status_code == 401, response.text
            assert response.json() == {
                "error": {"code": "unauthorized", "message": "Invalid or missing API key"}
            }
            assert response.headers["cache-control"] == "no-store"

    missing_cookie_headers = _db_headers(token=token)
    no_cookie = qa.client.get(
        f"{PATH}/{session_id}", headers=missing_cookie_headers
    )
    assert no_cookie.status_code == 401, no_cookie.text
    assert no_cookie.json() == denied
    assert no_cookie.headers["cache-control"] == "no-store"

    invalid_cookie = qa.client.post(
        f"{PATH}/{session_id}/messages",
        json={"type": "hint", "expected_revision": 0},
        headers={
            **missing_cookie_headers,
            "Cookie": "demo_session=forged",
        },
    )
    assert invalid_cookie.status_code == 401, invalid_cookie.text
    assert invalid_cookie.json() == denied
    assert invalid_cookie.headers["cache-control"] == "no-store"

    store = qa.app.state.math_tutor_sessions._records
    assert len(store) == 1
    assert next(iter(store.values())).revision == 0

    direct = qa.client.post(
        "/api/v1/math-tutor/sessions",
        json={},
        headers={"X-API-Key": KEY},
    )
    assert direct.status_code == 201, direct.text
    direct_body = direct.json()
    direct_id = direct_body["session"]["id"]
    direct_token = direct_body["session_token"]
    demo_reads_direct = qa.client.get(
        f"{PATH}/{direct_id}",
        headers=qa.headers("alice", token=direct_token),
    )
    assert demo_reads_direct.status_code == 404, demo_reads_direct.text
    assert demo_reads_direct.json() == not_found
    direct_reads_demo = qa.client.get(
        f"/api/v1/math-tutor/sessions/{session_id}",
        headers={"X-API-Key": KEY, "X-Math-Session-Token": token},
    )
    assert direct_reads_demo.status_code == 404, direct_reads_demo.text
    assert direct_reads_demo.json() == not_found
    demo_messages_direct = qa.client.post(
        f"{PATH}/{direct_id}/messages",
        json={"type": "hint", "expected_revision": 0},
        headers=qa.headers("alice", token=direct_token),
    )
    assert demo_messages_direct.status_code == 404, demo_messages_direct.text
    assert demo_messages_direct.json() == not_found


def test_disabled_feature_returns_fixed_404() -> None:
    testers = _Testers()
    settings = _settings(enabled=False)
    application = create_app()
    application.dependency_overrides[get_settings] = lambda: settings
    application.dependency_overrides[get_demo_tester_service] = lambda: testers
    cookie = create_session_token("alice", SECRET)
    headers = {
        "X-API-Key": KEY,
        "Cookie": f"demo_session={cookie}",
        "Origin": ORIGIN,
    }
    with TestClient(
        application, base_url=ORIGIN, raise_server_exceptions=False
    ) as client:
        for response in (
            client.post(PATH, json={}, headers=headers),
            client.get(f"{PATH}/{uuid4()}", headers=headers),
            client.post(
                f"{PATH}/{uuid4()}/messages",
                json={"type": "hint", "expected_revision": 0},
                headers=headers,
            ),
        ):
            assert response.status_code == 404, response.text
            assert response.json() == {
                "error": {"code": "not_found", "message": "Not Found"}
            }
            assert response.headers["cache-control"] == "no-store"
    assert len(application.state.math_tutor_sessions._records) == 0


def test_real_account_lifecycle_suspend_reactivate_revoke_and_expire(db_factory) -> None:
    alice = _add_tester(db_factory, "alice", secret="alice-key")
    bob = _add_tester(db_factory, "bob", secret="bob-key")

    def update(tester_id, **fields: object) -> None:
        with db_factory() as session:
            tester = session.get(DemoTester, tester_id)
            assert tester is not None
            for name, value in fields.items():
                setattr(tester, name, value)
            session.commit()

    application = _db_app(db_factory)
    with _db_client(application) as alice_client, _db_client(application) as bob_client:
        assert _sign_in(alice_client, "alice", "alice-key").status_code == 200
        assert _sign_in(bob_client, "bob", "bob-key").status_code == 200

        created = alice_client.post(
            PATH, json={}, headers=_db_headers()
        )
        assert created.status_code == 201, created.text
        body = created.json()
        session_id = body["session"]["id"]
        token = body["session_token"]
        hint = alice_client.post(
            f"{PATH}/{session_id}/messages",
            json={"type": "hint", "expected_revision": 0},
            headers=_db_headers(token=token),
        )
        assert hint.status_code == 200, hint.text
        store = alice_client.app.state.math_tutor_sessions
        record = store._records[UUID(session_id)]
        before_suspend = (
            record.revision,
            record.remaining_messages,
            record.last_feedback,
        )
        assert before_suspend[0] == 1

        update(alice.id, suspended_at=datetime.now(UTC))
        suspended_create = alice_client.post(
            PATH, json={}, headers=_db_headers()
        )
        assert suspended_create.status_code == 200, suspended_create.text
        assert suspended_create.json() == {
            "status": "suspended",
            "notice": "Demo access is suspended",
        }
        assert suspended_create.headers["cache-control"] == "no-store"
        for response in (
            alice_client.get(
                f"{PATH}/{session_id}", headers=_db_headers(token=token)
            ),
            alice_client.post(
                f"{PATH}/{session_id}/messages",
                json={"type": "hint", "expected_revision": 1},
                headers=_db_headers(token=token),
            ),
        ):
            assert response.status_code == 200, response.text
            assert response.json() == {
                "status": "suspended",
                "notice": "Demo access is suspended",
            }
            assert response.headers["cache-control"] == "no-store"
        assert len(store._records) == 1
        assert (
            record.revision,
            record.remaining_messages,
            record.last_feedback,
        ) == before_suspend

        update(alice.id, suspended_at=None)
        reactivated_create = alice_client.post(
            PATH, json={}, headers=_db_headers()
        )
        assert reactivated_create.status_code == 201, reactivated_create.text
        reactivated_read = alice_client.get(
            f"{PATH}/{session_id}", headers=_db_headers(token=token)
        )
        assert reactivated_read.status_code == 200, reactivated_read.text
        reactivated_hint = alice_client.post(
            f"{PATH}/{session_id}/messages",
            json={"type": "hint", "expected_revision": 1},
            headers=_db_headers(token=token),
        )
        assert reactivated_hint.status_code == 200, reactivated_hint.text
        assert reactivated_hint.json()["session"]["revision"] == 2
        count_before_revoke = len(store._records)

        update(alice.id, revoked_at=datetime.now(UTC))
        for response in (
            alice_client.post(PATH, json={}, headers=_db_headers()),
            alice_client.get(
                f"{PATH}/{session_id}", headers=_db_headers(token=token)
            ),
            alice_client.post(
                f"{PATH}/{session_id}/messages",
                json={"type": "hint", "expected_revision": 2},
                headers=_db_headers(token=token),
            ),
        ):
            assert response.status_code == 401, response.text
            assert response.json() == {
                "error": {
                    "code": "unauthorized",
                    "message": "Invalid or missing demo session",
                }
            }
            assert response.headers["cache-control"] == "no-store"
        assert len(store._records) == count_before_revoke
        assert record.revision == 2

        bob_created = bob_client.post(PATH, json={}, headers=_db_headers())
        assert bob_created.status_code == 201, bob_created.text
        bob_body = bob_created.json()
        bob_id = bob_body["session"]["id"]
        bob_token = bob_body["session_token"]
        bob_record = store._records[UUID(bob_id)]
        bob_before = (bob_record.revision, bob_record.remaining_messages)
        update(bob.id, expires_at=datetime.now(UTC) - timedelta(seconds=1))
        for response in (
            bob_client.post(PATH, json={}, headers=_db_headers()),
            bob_client.get(
                f"{PATH}/{bob_id}", headers=_db_headers(token=bob_token)
            ),
            bob_client.post(
                f"{PATH}/{bob_id}/messages",
                json={"type": "hint", "expected_revision": 0},
                headers=_db_headers(token=bob_token),
            ),
        ):
            assert response.status_code == 401, response.text
            assert response.json() == {
                "error": {
                    "code": "unauthorized",
                    "message": "Invalid or missing demo session",
                }
            }
            assert response.headers["cache-control"] == "no-store"
        assert len(store._records) == count_before_revoke + 1
        assert (bob_record.revision, bob_record.remaining_messages) == bob_before


def test_origin_matrix_mutations_and_get_without_origin(qa: QaHarness) -> None:
    bad_origins = (None, "", "https://evil.test", ORIGIN + "/", "https://TESTserver")
    for origin in bad_origins:
        response = qa.client.post(
            PATH,
            json={},
            headers=qa.headers("alice", origin=origin),
        )
        assert response.status_code == 400, (origin, response.text)
        assert response.json() == {
            "error": {
                "code": "bad_request",
                "message": "Invalid demo request origin",
            }
        }
        assert response.headers["cache-control"] == "no-store"
    assert len(qa.app.state.math_tutor_sessions._records) == 0

    session_id, token, _ = _create_demo_session(qa)
    read_without_origin = qa.client.get(
        f"{PATH}/{session_id}",
        headers=qa.headers("alice", token=token, origin=None),
    )
    assert read_without_origin.status_code == 200, read_without_origin.text
    record = qa.app.state.math_tutor_sessions._records[UUID(session_id)]
    before = (record.revision, record.remaining_messages)
    for origin in (None, "", "https://evil.test", ORIGIN + "/"):
        response = qa.client.post(
            f"{PATH}/{session_id}/messages",
            json={"type": "hint", "expected_revision": 0},
            headers=qa.headers("alice", token=token, origin=origin),
        )
        assert response.status_code == 400, (origin, response.text)
        assert response.json() == {
            "error": {
                "code": "bad_request",
                "message": "Invalid demo request origin",
            }
        }
        assert response.headers["cache-control"] == "no-store"
    assert (record.revision, record.remaining_messages) == before
    allowed_message = qa.client.post(
        f"{PATH}/{session_id}/messages",
        json={"type": "hint", "expected_revision": 0},
        headers=qa.headers("alice", token=token),
    )
    assert allowed_message.status_code == 200, allowed_message.text
    assert allowed_message.json()["session"]["revision"] == 1

    local_origin = "http://127.0.0.1:8000"
    testers = _Testers()
    local_settings = _settings(origin=local_origin, app_env="development")
    local_app = create_app()
    local_app.dependency_overrides[get_settings] = lambda: local_settings
    local_app.dependency_overrides[get_demo_tester_service] = lambda: testers
    local_app.state.math_tutor_sessions = MathTutorSessions(clock=_Clock())
    cookie = create_session_token("alice", SECRET)
    with TestClient(
        local_app, base_url=local_origin, raise_server_exceptions=False
    ) as local_client:
        allowed = local_client.post(
            PATH,
            json={},
            headers={
                "X-API-Key": KEY,
                "Cookie": f"demo_session={cookie}",
                "Origin": local_origin,
            },
        )
        assert allowed.status_code == 201, allowed.text
        foreign = local_client.post(
            PATH,
            json={},
            headers={
                "X-API-Key": KEY,
                "Cookie": f"demo_session={cookie}",
                "Origin": ORIGIN,
            },
        )
        assert foreign.status_code == 400, foreign.text


def test_strict_bodies_errors_quota_and_capacity(
    qa: QaHarness, monkeypatch
) -> None:
    malformed = qa.client.post(
        PATH,
        content=b"{",
        headers={**qa.headers("alice"), "Content-Type": "application/json"},
    )
    assert malformed.status_code == 400, malformed.text
    assert malformed.json() == {
        "error": {"code": "bad_request", "message": "Malformed request body"}
    }
    assert malformed.headers["cache-control"] == "no-store"

    for body in ({"root": 6}, {"level": "expert"}):
        invalid = qa.client.post(PATH, json=body, headers=qa.headers("alice"))
        assert invalid.status_code == 422, (body, invalid.text)
        assert invalid.json()["error"]["code"] == "validation_error"
        assert invalid.headers["cache-control"] == "no-store"
    assert len(qa.app.state.math_tutor_sessions._records) == 0

    session_id, token, _ = _create_demo_session(qa)
    invalid_uuid = qa.client.get(
        f"{PATH}/not-a-uuid", headers=qa.headers("alice", token=token)
    )
    assert invalid_uuid.status_code == 422, invalid_uuid.text
    assert invalid_uuid.json()["error"]["code"] == "validation_error"
    assert "not-a-uuid" not in invalid_uuid.text
    assert invalid_uuid.headers["cache-control"] == "no-store"

    invalid_messages = (
        {"type": "hint", "expected_revision": 0, "extra": 1},
        {"type": "step", "text": "", "expected_revision": 0},
        {"type": "step", "text": "x" * 257, "expected_revision": 0},
        {"type": "hint", "text": "x", "expected_revision": 0},
        {"type": "question", "text": "x" * 513, "expected_revision": 0},
        {"type": "question", "text": "Why?", "expected_revision": -1},
        {"type": "hint", "expected_revision": "0"},
        {"type": "hint", "expected_revision": True},
        {"type": "other", "expected_revision": 0},
    )
    for body in invalid_messages:
        response = qa.client.post(
            f"{PATH}/{session_id}/messages",
            json=body,
            headers=qa.headers("alice", token=token),
        )
        assert response.status_code == 422, (body, response.text)
        assert response.json()["error"]["code"] == "validation_error"
        assert response.headers["cache-control"] == "no-store"
        assert "x" * 257 not in response.text
        assert "Why?" not in response.text
    malformed_message = qa.client.post(
        f"{PATH}/{session_id}/messages",
        content=b"{",
        headers={
            **qa.headers("alice", token=token),
            "Content-Type": "application/json",
        },
    )
    assert malformed_message.status_code == 400, malformed_message.text
    assert malformed_message.headers["cache-control"] == "no-store"

    record = qa.app.state.math_tutor_sessions._records[UUID(session_id)]
    assert (record.revision, record.remaining_messages) == (0, 40)

    stale = qa.client.post(
        f"{PATH}/{session_id}/messages",
        json={"type": "hint", "expected_revision": 1},
        headers=qa.headers("alice", token=token),
    )
    assert stale.status_code == 409, stale.text
    assert stale.json() == {
        "error": {"code": "http_error", "message": "Session revision conflict"}
    }
    assert stale.headers["cache-control"] == "no-store"
    assert record.revision == 0

    valid = qa.client.post(
        f"{PATH}/{session_id}/messages",
        json={"type": "hint", "expected_revision": 0},
        headers=qa.headers("alice", token=token),
    )
    assert valid.status_code == 200, valid.text
    assert valid.json()["session"]["revision"] == 1
    stale_again = qa.client.post(
        f"{PATH}/{session_id}/messages",
        json={"type": "hint", "expected_revision": 0},
        headers=qa.headers("alice", token=token),
    )
    assert stale_again.status_code == 409, stale_again.text

    for _ in range(2):
        assert _create_demo_session(qa)[0] != session_id
    limited = qa.client.post(PATH, json={}, headers=qa.headers("alice"))
    assert limited.status_code == 429, limited.text
    assert limited.json() == {
        "error": {"code": "http_error", "message": "Demo session limit reached"}
    }
    assert limited.headers["cache-control"] == "no-store"
    store = qa.app.state.math_tutor_sessions
    assert len(store._records) == 3

    monkeypatch.setattr("app.services.math_tutor_sessions.MAX_SESSIONS", 3)
    full = qa.client.post(PATH, json={}, headers=qa.headers("bob"))
    assert full.status_code == 503, full.text
    assert full.json() == {
        "error": {"code": "service_unavailable", "message": "Session capacity reached"}
    }
    assert full.headers["cache-control"] == "no-store"
    assert len(store._records) == 3


def test_demo_limits_expiry_slot_recovery_and_direct_path_unchanged(qa: QaHarness) -> None:
    session_ids = []
    for _ in range(3):
        session_id, _, _ = _create_demo_session(qa)
        session_ids.append(session_id)
    limited = qa.client.post(PATH, json={}, headers=qa.headers("alice"))
    assert limited.status_code == 429, limited.text
    assert limited.json() == {
        "error": {"code": "http_error", "message": "Demo session limit reached"}
    }
    assert limited.headers["cache-control"] == "no-store"

    direct_ids = []
    for _ in range(4):
        direct = qa.client.post(
            "/api/v1/math-tutor/sessions",
            json={},
            headers={"X-API-Key": KEY},
        )
        assert direct.status_code == 201, direct.text
        direct_ids.append(direct.json()["session"]["id"])
    assert len(set(direct_ids)) == 4
    assert len(qa.app.state.math_tutor_sessions._records) == 7

    # The direct path does not alter the demo-tester cap; expiry frees the slots.
    assert len(session_ids) == 3
    qa.clock.advance(IDLE_SECONDS)
    recovered_id, recovered_token, _ = _create_demo_session(qa)
    assert recovered_id not in session_ids
    store = qa.app.state.math_tutor_sessions
    assert len(store._records) == 1
    old_read = qa.client.get(
        f"{PATH}/{session_ids[0]}",
        headers=qa.headers("alice", token="stale-token"),
    )
    assert old_read.status_code == 404, old_read.text

    headers = qa.headers("alice", token=recovered_token)
    for revision in range(MAX_MESSAGES):
        response = qa.client.post(
            f"{PATH}/{recovered_id}/messages",
            json={"type": "hint", "expected_revision": revision},
            headers=headers,
        )
        assert response.status_code == 200, (revision, response.text)
    exhausted = qa.client.post(
        f"{PATH}/{recovered_id}/messages",
        json={"type": "hint", "expected_revision": MAX_MESSAGES},
        headers=headers,
    )
    assert exhausted.status_code == 429, exhausted.text
    assert exhausted.json() == {
        "error": {"code": "http_error", "message": "Session message limit reached"}
    }
    assert exhausted.headers["cache-control"] == "no-store"


def test_concurrent_demo_and_global_creation_are_atomic(monkeypatch) -> None:
    owner = uuid4()
    store = MathTutorSessions(clock=lambda: 1000.0)
    barrier = threading.Barrier(12)

    def create_demo(_: int) -> str:
        barrier.wait(timeout=2)
        try:
            store.create(audience="demo", owner=owner)
            return "ok"
        except DemoSessionLimit:
            return "limit"

    with ThreadPoolExecutor(max_workers=12) as pool:
        outcomes = list(pool.map(create_demo, range(12)))
    assert outcomes.count("ok") == 3
    assert outcomes.count("limit") == 9
    assert len(store._records) == 3

    monkeypatch.setattr("app.services.math_tutor_sessions.MAX_SESSIONS", 5)
    global_store = MathTutorSessions(clock=lambda: 1000.0)
    global_barrier = threading.Barrier(12)

    def create_global(_: int) -> str:
        global_barrier.wait(timeout=2)
        try:
            global_store.create()
            return "ok"
        except SessionCapacity:
            return "capacity"

    with ThreadPoolExecutor(max_workers=12) as pool:
        global_outcomes = list(pool.map(create_global, range(12)))
    assert global_outcomes.count("ok") == 5
    assert global_outcomes.count("capacity") == 7
    assert len(global_store._records) == 5


def test_question_rate_limits_do_not_consume_turn_or_call_provider(
    qa: QaHarness, monkeypatch
) -> None:
    question = "Почему нужно делить обе части равенства?"
    llm_settings = _settings(llm_enabled=True)
    factory = _FakeFactory()
    qa.app.dependency_overrides[get_settings] = lambda: llm_settings
    qa.app.state.math_tutor_questions = MathTutorQuestions(factory, clock=qa.clock)
    session_id, token, _ = _create_demo_session(qa)
    headers = qa.headers("alice", token=token)
    for revision in range(QUESTIONS_PER_MINUTE_PER_TESTER):
        response = qa.client.post(
            f"{PATH}/{session_id}/messages",
            json={"type": "question", "text": question, "expected_revision": revision},
            headers=headers,
        )
        assert response.status_code == 200, (revision, response.text)
        assert response.json()["session"]["revision"] == revision + 1
    assert len(factory.provider.requests) == QUESTIONS_PER_MINUTE_PER_TESTER
    blocked = qa.client.post(
        f"{PATH}/{session_id}/messages",
        json={
            "type": "question",
            "text": question,
            "expected_revision": QUESTIONS_PER_MINUTE_PER_TESTER,
        },
        headers=headers,
    )
    assert blocked.status_code == 429, blocked.text
    assert blocked.json() == {
        "error": {"code": "http_error", "message": "Question rate limit reached"}
    }
    assert blocked.headers["cache-control"] == "no-store"
    assert len(factory.provider.requests) == QUESTIONS_PER_MINUTE_PER_TESTER
    read = qa.client.get(f"{PATH}/{session_id}", headers=headers)
    assert read.status_code == 200, read.text
    assert read.json()["session"]["revision"] == QUESTIONS_PER_MINUTE_PER_TESTER
    assert read.json()["session"]["remaining_messages"] == 30
    hint = qa.client.post(
        f"{PATH}/{session_id}/messages",
        json={
            "type": "hint",
            "expected_revision": QUESTIONS_PER_MINUTE_PER_TESTER,
        },
        headers=headers,
    )
    assert hint.status_code == 200, hint.text
    assert hint.json()["session"]["last_feedback"]["code"] == "hint"
    qa.clock.advance(60.0)
    after_window = qa.client.post(
        f"{PATH}/{session_id}/messages",
        json={
            "type": "question",
            "text": question,
            "expected_revision": QUESTIONS_PER_MINUTE_PER_TESTER + 1,
        },
        headers=headers,
    )
    assert after_window.status_code == 200, after_window.text
    assert len(factory.provider.requests) == QUESTIONS_PER_MINUTE_PER_TESTER + 1

    monkeypatch.setattr(
        "app.services.math_tutor_questions.GLOBAL_QUESTIONS_PER_MINUTE", 1
    )
    global_factory = _FakeFactory()
    qa.app.state.math_tutor_questions = MathTutorQuestions(
        global_factory, clock=qa.clock
    )
    second_id, second_token, _ = _create_demo_session(qa, "bob")
    first_question = qa.client.post(
        f"{PATH}/{session_id}/messages",
        json={
            "type": "question",
            "text": question,
            "expected_revision": QUESTIONS_PER_MINUTE_PER_TESTER + 2,
        },
        headers=headers,
    )
    assert first_question.status_code == 200, first_question.text
    second_headers = qa.headers("bob", token=second_token)
    second_blocked = qa.client.post(
        f"{PATH}/{second_id}/messages",
        json={"type": "question", "text": question, "expected_revision": 0},
        headers=second_headers,
    )
    assert second_blocked.status_code == 429, second_blocked.text
    assert second_blocked.json() == {
        "error": {"code": "http_error", "message": "Question rate limit reached"}
    }
    assert second_blocked.headers["cache-control"] == "no-store"
    assert len(global_factory.provider.requests) == 1


def test_disabled_llm_question_fallback_never_calls_provider(qa: QaHarness) -> None:
    factory = _FakeFactory()
    qa.app.state.math_tutor_questions = MathTutorQuestions(factory, clock=qa.clock)
    session_id, token, _ = _create_demo_session(qa)
    response = qa.client.post(
        f"{PATH}/{session_id}/messages",
        json={
            "type": "question",
            "text": "Почему?",
            "expected_revision": 0,
        },
        headers=qa.headers("alice", token=token),
    )
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    feedback = response.json()["session"]["last_feedback"]
    assert (feedback["code"], feedback["degraded"]) == ("fallback", True)
    assert factory.provider.requests == []
    assert response.json()["session"]["revision"] == 1


def test_in_flight_demo_question_race_allows_one_transition() -> None:
    factory = _BlockingFactory()
    settings = _settings(llm_enabled=True)
    store = MathTutorSessions(clock=lambda: 1000.0)
    questions = MathTutorQuestions(factory, clock=lambda: 1000.0)
    owner = uuid4()
    created = store.create(audience="demo", owner=owner)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(
            answer_question,
            store,
            questions,
            created.session.id,
            created.token,
            audience="demo",
            owner=owner,
            principal_id=str(owner),
            expected_revision=0,
            text="Почему нужно делить обе части?",
            settings=settings,
        )
        assert factory.entered.wait(timeout=2)
        with pytest.raises(SessionConflict):
            store.message(
                created.session.id,
                created.token,
                audience="demo",
                owner=owner,
                kind="hint",
                expected_revision=0,
            )
        with pytest.raises(SessionConflict):
            store.begin_question(
                created.session.id,
                created.token,
                audience="demo",
                owner=owner,
                expected_revision=0,
            )
        assert store.read(
            created.session.id,
            created.token,
            audience="demo",
            owner=owner,
        ).revision == 0
        factory.release.set()
        snapshot = future.result(timeout=3)
    assert snapshot.revision == 1
    assert snapshot.last_feedback.code == "explanation"
    assert factory.calls == 1


def test_privacy_no_store_and_redacted_logs(qa: QaHarness, caplog) -> None:
    llm_settings = _settings(llm_enabled=True)
    factory = _FakeFactory("provider-secret-output")
    qa.app.dependency_overrides[get_settings] = lambda: llm_settings
    qa.app.state.math_tutor_questions = MathTutorQuestions(factory, clock=qa.clock)
    marker = "private-question-marker-98765"
    with caplog.at_level(logging.INFO):
        created = qa.client.post(PATH, json={}, headers=qa.headers("alice"))
        assert created.status_code == 201, created.text
        body = created.json()
        session_id = body["session"]["id"]
        token = body["session_token"]
        read = qa.client.get(
            f"{PATH}/{session_id}",
            headers=qa.headers("alice", token=token),
        )
        assert read.status_code == 200, read.text
        assert read.headers["cache-control"] == "no-store"
        response = qa.client.post(
            f"{PATH}/{session_id}/messages",
            json={
                "type": "question",
                "text": marker,
                "expected_revision": 0,
            },
            headers=qa.headers("alice", token=token),
        )
        assert response.status_code == 200, response.text
        assert response.headers["cache-control"] == "no-store"
        feedback = response.json()["session"]["last_feedback"]
        assert (feedback["code"], feedback["degraded"]) == ("fallback", True)
        for text in (read.text, response.text):
            for forbidden in (marker, token, KEY, SECRET, "provider-secret-output", '"root"'):
                assert forbidden not in text
        app_messages = [
            record.getMessage()
            for record in caplog.records
            if record.name.startswith("app.")
        ]
        joined = "\n".join(app_messages)
        for forbidden in (
            marker,
            token,
            KEY,
            SECRET,
            "provider-secret-output",
            "Признаки уравнения",
        ):
            assert forbidden not in joined
        assert len(factory.provider.requests) == 1
