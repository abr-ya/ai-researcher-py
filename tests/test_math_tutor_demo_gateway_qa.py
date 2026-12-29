"""Expanded local QA for the protected Math Tutor demo gateway (ops-026)."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.api.demo.session import get_demo_tester_service
from app.core.config import Settings, get_settings
from app.core.database import get_session
from app.main import create_app
from app.models.demo_tester import DemoTester
from app.services.demo_testers import create_session_token
from app.services.math_tutor_engine import ExerciseView, GeneratedExercise, parse_equation
from app.services.math_tutor_questions import MathTutorQuestions
from app.services.math_tutor_sessions import MathTutorSessions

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
) -> Settings:
    return Settings(
        _env_file=None,
        app_env=app_env,
        api_key=KEY,
        demo_session_secret=SECRET,
        math_tutor_enabled=enabled,
        math_tutor_demo_allowed_origin=origin,
        llm_enabled=False,
    )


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


def _db_client(
    factory,
    *,
    settings: Settings | None = None,
) -> TestClient:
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
    return TestClient(application, base_url=ORIGIN, raise_server_exceptions=False)


def _sign_in(client: TestClient, username: str, secret: str = "tester-key"):
    return client.post(
        SESSION_PATH,
        json={"username": username, "secret": secret},
        headers={"X-API-Key": KEY},
    )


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

    with _db_client(db_factory) as alice_client, _db_client(db_factory) as bob_client:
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
