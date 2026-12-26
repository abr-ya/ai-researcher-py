"""Offline protected demo smoke checks with a disposable PostgreSQL store."""

import logging
from collections.abc import Iterator
from contextlib import nullcontext
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.database import get_session
from app.core.llm import FakeLLMProvider, LLMErrorCategory, LLMResult, LLMUsage
from app.main import create_app
from app.models.demo_model_interaction import DemoModelInteraction
from app.models.demo_tester import DemoTester
from app.repositories.demo_model_interactions import DemoModelInteractionRepository
from app.services.demo_model_smoke import QUESTION_ID, QUESTION_TEXT

PATH = "/api/demo/v1/model-smoke"
SESSION_PATH = "/api/demo/v1/session"
KEY = "test-api-key"
SECRET = "demo-session-secret-of-the-test-32"
ORIGIN = "https://testserver"
HEADERS = {"X-API-Key": KEY, "Origin": ORIGIN}


@pytest.fixture
def factory(test_engine):
    return sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)


def _tester(factory, username="alice", *, expires_at=None, **values):
    with factory() as session:
        tester = DemoTester(
            username=username,
            secret="tester-key",
            expires_at=expires_at or datetime.now(UTC) + timedelta(days=1),
            **values,
        )
        session.add(tester)
        session.commit()
        return tester.id


def _client(factory, *, enabled=True, per_tester=3, global_limit=20, llm_enabled=True):
    settings = Settings(
        api_key=KEY,
        demo_session_secret=SECRET,
        demo_model_smoke_enabled=enabled,
        demo_model_smoke_allowed_origin=ORIGIN if enabled else "",
        demo_model_smoke_per_tester_limit=per_tester,
        demo_model_smoke_global_limit=global_limit,
        llm_enabled=llm_enabled,
        llm_api_key="fake-provider-key",
    )
    application = create_app()

    def test_session() -> Iterator[Session]:
        with factory() as session:
            try:
                yield session
            except Exception:
                session.rollback()
                raise

    application.dependency_overrides[get_settings] = lambda: settings
    application.dependency_overrides[get_session] = test_session
    return TestClient(application, base_url=ORIGIN, raise_server_exceptions=False)


def _sign_in(client, username="alice"):
    response = client.post(
        SESSION_PATH,
        json={"username": username, "secret": "tester-key"},
        headers={"X-API-Key": KEY},
    )
    assert response.status_code == 200, response.text


def _fake(monkeypatch, *, result=None, failure=None):
    provider = FakeLLMProvider(result=result, failure=failure)
    monkeypatch.setattr(
        "app.services.demo_model_smoke.create_llm_provider",
        lambda settings: nullcontext(provider),
    )
    return provider


def _result(*, answer="Равенство двух выражений.", usage=None):
    return LLMResult(content=answer, provider="fake", duration_ms=10, usage=usage)


def test_active_tester_gets_real_answer_and_only_own_history(factory, monkeypatch):
    alice = _tester(factory)
    _tester(factory, "bob")
    provider = _fake(
        monkeypatch,
        result=_result(usage=LLMUsage(input_tokens=8, output_tokens=5)),
    )
    with _client(factory) as client:
        _sign_in(client)
        response = client.post(PATH, json={}, headers=HEADERS)
        assert response.status_code == 200, response.text
        assert response.headers["cache-control"] == "no-store"
        interaction = response.json()["interaction"]
        assert interaction["question_id"] == QUESTION_ID
        assert interaction["answer"] == "Равенство двух выражений."
        assert interaction["usage"] == {"input_tokens": 8, "output_tokens": 5}
        assert "fake-provider-key" not in response.text
        assert len(provider.requests) == 1
        assert provider.requests[0].user_prompt == QUESTION_TEXT
        assert provider.requests[0].max_output_tokens == 128
        assert provider.requests[0].tools == ()
        history = client.get(PATH, headers={"X-API-Key": KEY})
        assert history.status_code == 200
        assert history.headers["cache-control"] == "no-store"
        assert history.json()["fixed_question"] == {"id": QUESTION_ID, "text": QUESTION_TEXT}
        assert history.json()["items"] == [interaction]
        assert history.json()["total"] == 1
        assert history.json()["usage_totals"] == {
            "attempts": 1, "input_tokens": 8, "output_tokens": 5, "unknown_usage": 0,
        }
        assert alice is not None

    with _client(factory) as bob_client:
        _sign_in(bob_client, "bob")
        bob_history = bob_client.get(PATH, headers={"X-API-Key": KEY})
        assert bob_history.json()["items"] == []
        assert bob_history.json()["usage_totals"]["input_tokens"] is None
        assert interaction["id"] not in bob_history.text


def test_missing_credentials_and_disabled_route_fail_closed(factory, monkeypatch):
    _tester(factory)
    provider = _fake(monkeypatch, result=_result())
    with _client(factory) as client:
        assert client.get(PATH).status_code == 401
        assert client.post(PATH, json={}, headers=HEADERS).status_code == 401
        _sign_in(client)
        assert client.post(PATH, json={}, headers={"Origin": ORIGIN}).status_code == 401
        for headers in ({"X-API-Key": KEY}, {**HEADERS, "Origin": "https://evil.test"}):
            response = client.post(PATH, json={}, headers=headers)
            assert response.status_code == 400
            assert response.headers["cache-control"] == "no-store"
        assert client.post(PATH, json={"prompt": "secret"}, headers=HEADERS).status_code == 422
    with _client(factory, enabled=False) as client:
        _sign_in(client)
        assert client.get(PATH, headers={"X-API-Key": KEY}).status_code == 404
        assert client.post(PATH, json={}, headers=HEADERS).status_code == 404
    assert provider.requests == []


def test_suspended_and_revoked_testers_see_no_records(factory, monkeypatch):
    tester_id = _tester(factory)
    provider = _fake(monkeypatch, result=_result())
    with _client(factory) as client:
        _sign_in(client)
        with factory() as session:
            tester = session.get(DemoTester, tester_id)
            tester.suspended_at = datetime.now(UTC)
            session.commit()
        assert client.get(PATH, headers={"X-API-Key": KEY}).json() == {
            "username": "alice", "status": "suspended", "notice": "Demo access is suspended"
        }
        assert client.post(PATH, json={}, headers=HEADERS).status_code == 200
        with factory() as session:
            tester = session.get(DemoTester, tester_id)
            tester.revoked_at = datetime.now(UTC)
            session.commit()
        assert client.get(PATH, headers={"X-API-Key": KEY}).status_code == 401
        assert client.post(PATH, json={}, headers=HEADERS).status_code == 401
    assert provider.requests == []


def test_provider_failure_consumes_budget_without_leaking_error(factory, monkeypatch, caplog):
    tester_id = _tester(factory)
    provider = _fake(monkeypatch, failure=LLMErrorCategory.UNAVAILABLE)
    caplog.set_level(logging.INFO)
    with _client(factory, per_tester=1) as client:
        _sign_in(client)
        response = client.post(PATH, json={}, headers=HEADERS)
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "service_unavailable"
        assert client.post(PATH, json={}, headers=HEADERS).status_code == 429
        history = client.get(PATH, headers={"X-API-Key": KEY}).json()
        assert history["total"] == 1
        assert history["items"][0]["outcome"] == "failed"
        assert history["items"][0]["answer"] is None
        assert history["items"][0]["usage"] == {
            "input_tokens": None, "output_tokens": None,
        }
        assert history["usage_totals"]["unknown_usage"] == 1
    assert len(provider.requests) == 1
    assert "fake-provider-key" not in caplog.text
    assert QUESTION_TEXT not in caplog.text
    with factory() as session:
        assert session.query(DemoModelInteraction).filter_by(tester_id=tester_id).count() == 1


def test_unusable_output_is_failed_and_no_answer_is_stored(factory, monkeypatch):
    _tester(factory)
    _fake(monkeypatch, result=_result(answer="x" * 1001))
    with _client(factory) as client:
        _sign_in(client)
        assert client.post(PATH, json={}, headers=HEADERS).status_code == 503
        record = client.get(PATH, headers={"X-API-Key": KEY}).json()["items"][0]
        assert record["outcome"] == "failed"
        assert record["answer"] is None


def test_provider_is_clamped_and_unknown_usage_remains_unknown(factory, monkeypatch):
    _tester(factory)
    provider = FakeLLMProvider(result=_result())
    effective_settings = []

    def provider_factory(settings):
        effective_settings.append(settings)
        return nullcontext(provider)

    monkeypatch.setattr(
        "app.services.demo_model_smoke.create_llm_provider", provider_factory
    )
    with _client(factory) as client:
        _sign_in(client)
        response = client.post(PATH, json={}, headers=HEADERS)
        assert response.status_code == 200
        assert response.json()["interaction"]["usage"] == {
            "input_tokens": None, "output_tokens": None,
        }
        totals = client.get(PATH, headers={"X-API-Key": KEY}).json()["usage_totals"]
        assert totals["input_tokens"] is None
        assert totals["output_tokens"] is None
        assert totals["unknown_usage"] == 1
    assert len(effective_settings) == 1
    assert effective_settings[0].llm_timeout_seconds == 8.0
    assert effective_settings[0].llm_max_output_tokens == 128


def test_missing_llm_configuration_refuses_before_reservation(factory, monkeypatch):
    _tester(factory)
    provider = _fake(monkeypatch, result=_result())
    with _client(factory, llm_enabled=False) as client:
        _sign_in(client)
        assert client.post(PATH, json={}, headers=HEADERS).status_code == 503
        assert client.get(PATH, headers={"X-API-Key": KEY}).json()["total"] == 0
    assert provider.requests == []


def test_global_cap_applies_across_tester_accounts(factory, monkeypatch):
    _tester(factory)
    _tester(factory, "bob")
    provider = _fake(monkeypatch, result=_result())
    with _client(factory, global_limit=1) as alice:
        _sign_in(alice)
        assert alice.post(PATH, json={}, headers=HEADERS).status_code == 200
    with _client(factory, global_limit=1) as bob:
        _sign_in(bob, "bob")
        response = bob.post(PATH, json={}, headers=HEADERS)
        assert response.status_code == 429
        assert response.json()["error"]["code"] == "http_error"
        assert bob.get(PATH, headers={"X-API-Key": KEY}).json()["total"] == 0
    assert len(provider.requests) == 1


def test_admission_database_failure_starts_no_model_call(factory, monkeypatch):
    _tester(factory)
    provider = _fake(monkeypatch, result=_result())

    def broken_reserve(*args, **kwargs):
        raise RuntimeError("database-secret-error")

    monkeypatch.setattr(DemoModelInteractionRepository, "reserve", broken_reserve)
    with _client(factory) as client:
        _sign_in(client)
        response = client.post(PATH, json={}, headers=HEADERS)
        assert response.status_code == 503
        assert "database-secret-error" not in response.text
    assert provider.requests == []


def test_final_commit_failure_never_exposes_unrecorded_answer(factory, monkeypatch):
    _tester(factory)
    provider = _fake(monkeypatch, result=_result(answer="private answer"))
    original = DemoModelInteractionRepository.finish

    def broken_finish(self, *, outcome, **kwargs):
        if outcome == "succeeded":
            raise RuntimeError("secret final write error")
        return original(self, outcome=outcome, **kwargs)

    monkeypatch.setattr(DemoModelInteractionRepository, "finish", broken_finish)
    with _client(factory) as client:
        _sign_in(client)
        response = client.post(PATH, json={}, headers=HEADERS)
        assert response.status_code == 503
        assert "private answer" not in response.text
        assert "secret final write error" not in response.text
        history = client.get(PATH, headers={"X-API-Key": KEY}).json()
        assert history["total"] == 1
        assert history["items"][0]["answer"] is None
    assert len(provider.requests) == 1


@pytest.mark.parametrize("failure", [LLMErrorCategory.TIMEOUT, LLMErrorCategory.UNAVAILABLE])
def test_provider_safe_failures_keep_a_failed_record(factory, monkeypatch, failure):
    _tester(factory)
    _fake(monkeypatch, failure=failure)
    with _client(factory) as client:
        _sign_in(client)
        assert client.post(PATH, json={}, headers=HEADERS).status_code == 503
        history = client.get(PATH, headers={"X-API-Key": KEY}).json()
        assert history["items"][0]["outcome"] == "failed"


def test_expired_tester_cannot_call_or_read_history(factory, monkeypatch):
    _tester(factory)
    provider = _fake(monkeypatch, result=_result())
    with _client(factory) as client:
        _sign_in(client)
        with factory() as session:
            tester = session.query(DemoTester).filter_by(username="alice").one()
            tester.expires_at = datetime.now(UTC) - timedelta(seconds=1)
            session.commit()
        assert client.get(PATH, headers={"X-API-Key": KEY}).status_code == 401
        assert client.post(PATH, json={}, headers=HEADERS).status_code == 401
    assert provider.requests == []
