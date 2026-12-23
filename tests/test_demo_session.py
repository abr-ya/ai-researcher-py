"""Tests of the demo session API, cookie signing, throttle and attempt logs."""

import logging
import re
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.database import get_session
from app.main import create_app
from app.models.demo_tester import DemoTester
from app.services.demo_testers import (
    SESSION_COOKIE_NAME,
    SESSION_TTL_SECONDS,
    THROTTLE_BLOCK_SECONDS,
    THROTTLE_FAILURE_LIMIT,
    SignInThrottle,
    create_session_token,
    hash_secret,
    read_session_token,
)

SESSION_PATH = "/api/demo/v1/session"
TEST_API_KEY = "key-of-the-test"
TEST_DEMO_SECRET = "demo-session-secret-of-the-test-32"
FIXED_NOW = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)
LOG_LOGGER = "app.api.demo.session"


@pytest.fixture
def session_factory(test_engine):
    return sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)


def _create_tester(
    session_factory,
    username: str = "alice",
    secret: str = "tester-secret",
    *,
    hashed: bool = False,
    expires_at: datetime | None = None,
    suspended_at: datetime | None = None,
    revoked_at: datetime | None = None,
) -> DemoTester:
    with session_factory() as session:
        tester = DemoTester(
            username=username,
            secret=hash_secret(secret) if hashed else secret,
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


def _update_tester(session_factory, tester_id, **fields: object) -> None:
    with session_factory() as session:
        tester = session.get(DemoTester, tester_id)
        assert tester is not None
        for name, value in fields.items():
            setattr(tester, name, value)
        session.commit()


def _make_client(
    session_factory,
    *,
    api_key: str = TEST_API_KEY,
    secret: str = TEST_DEMO_SECRET,
    throttle: SignInThrottle | None = None,
) -> TestClient:
    application = create_app()
    settings = Settings(api_key=api_key, demo_session_secret=secret)

    def test_session() -> Iterator[Session]:
        with session_factory() as session:
            try:
                yield session
            except Exception:
                session.rollback()
                raise

    application.dependency_overrides[get_settings] = lambda: settings
    application.dependency_overrides[get_session] = test_session
    if throttle is not None:
        application.state.demo_sign_in_throttle = throttle
    return TestClient(application, base_url="https://testserver", raise_server_exceptions=False)


def _sign_in(
    client: TestClient,
    username: str = "alice",
    secret: str = "tester-secret",
    *,
    address: str | None = None,
    user_agent: str | None = None,
):
    headers = {"X-API-Key": TEST_API_KEY}
    if address is not None:
        headers["X-Real-IP"] = address
    if user_agent is not None:
        headers["User-Agent"] = user_agent
    return client.post(
        SESSION_PATH, json={"username": username, "secret": secret}, headers=headers
    )


def _sign_in_records(caplog) -> list:
    return [record for record in caplog.records if record.name == LOG_LOGGER]


def _cookie_token(response) -> str:
    header = response.headers.get("set-cookie", "")
    match = re.search(rf"{SESSION_COOKIE_NAME}=([^;]*)", header)
    assert match is not None
    return match.group(1)


def _assert_cookie_header(header: str) -> None:
    lowered = header.lower()
    assert f"{SESSION_COOKIE_NAME}=" in header
    assert "httponly" in lowered
    assert "secure" in lowered
    assert "samesite=lax" in lowered
    assert "path=/" in lowered
    assert f"max-age={SESSION_TTL_SECONDS}" in lowered


def test_sign_in_sets_a_secure_http_only_cookie_and_returns_active_state(session_factory):
    _create_tester(session_factory)

    with _make_client(session_factory) as client:
        response = client.post(
            SESSION_PATH,
            json={"username": "  ALICE  ", "secret": "tester-secret"},
            headers={"X-API-Key": TEST_API_KEY},
        )

        assert response.status_code == 200
        assert response.json() == {"username": "alice", "status": "active"}
        _assert_cookie_header(response.headers["set-cookie"])
        token = _cookie_token(response)
        assert "tester-secret" not in token
        assert TEST_DEMO_SECRET not in token
        assert read_session_token(token, TEST_DEMO_SECRET) == "alice"

        state = client.get(SESSION_PATH, headers={"X-API-Key": TEST_API_KEY})
        assert state.status_code == 200
        assert state.json() == {"username": "alice", "status": "active"}
        assert "notice" not in state.json()


def test_a_suspended_tester_can_sign_in_and_sees_the_notice(session_factory):
    _create_tester(session_factory, suspended_at=FIXED_NOW)

    with _make_client(session_factory) as client:
        response = client.post(
            SESSION_PATH,
            json={"username": "alice", "secret": "tester-secret"},
            headers={"X-API-Key": TEST_API_KEY},
        )
        assert response.status_code == 200
        assert response.json() == {"username": "alice", "status": "suspended"}

        state = client.get(SESSION_PATH, headers={"X-API-Key": TEST_API_KEY})
        assert state.status_code == 200
        assert state.json() == {
            "username": "alice",
            "status": "suspended",
            "notice": "Demo access is suspended",
        }


@pytest.mark.parametrize(
    ("case", "expected_message"),
    [
        pytest.param("wrong-secret", "Invalid demo credentials", id="wrong-secret"),
        pytest.param("unknown", "Invalid demo credentials", id="unknown"),
        pytest.param("revoked", "Invalid demo credentials", id="revoked"),
        pytest.param(
            "expired-correct", "Demo access period has expired", id="expired-correct"
        ),
        pytest.param("expired-wrong", "Invalid demo credentials", id="expired-wrong"),
    ],
)
def test_bad_credentials_return_401_without_a_cookie(
    session_factory, case, expected_message
):
    username = "nobody" if case == "unknown" else "alice"
    if case != "unknown":
        _create_tester(
            session_factory,
            revoked_at=FIXED_NOW if case == "revoked" else None,
            expires_at=(
                FIXED_NOW - timedelta(seconds=1) if case.startswith("expired") else None
            ),
        )
    secret = (
        "wrong-secret" if case in ("wrong-secret", "expired-wrong") else "tester-secret"
    )

    with _make_client(session_factory) as client:
        response = client.post(
            SESSION_PATH,
            json={"username": username, "secret": secret},
            headers={"X-API-Key": TEST_API_KEY},
        )

    assert response.status_code == 401
    assert response.json() == {
        "error": {"code": "unauthorized", "message": expected_message}
    }
    assert "set-cookie" not in response.headers


def test_a_hashed_stored_key_still_signs_in(session_factory):
    # the rehash escalation stays a data-only rewrite of the stored column
    _create_tester(session_factory, hashed=True)

    with _make_client(session_factory) as client:
        response = _sign_in(client)

    assert response.status_code == 200
    assert response.json() == {"username": "alice", "status": "active"}


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({"username": "alice"}, id="missing-secret"),
        pytest.param({"secret": "secret"}, id="missing-username"),
        pytest.param({"username": "", "secret": "secret"}, id="blank-username"),
        pytest.param({"username": "   ", "secret": "secret"}, id="spaces-username"),
        pytest.param({"username": "alice", "secret": ""}, id="blank-secret"),
        pytest.param({"username": "alice", "secret": "   "}, id="spaces-secret"),
        pytest.param({"username": "alice", "secret": "x", "extra": 1}, id="extra-field"),
        pytest.param({"username": 42, "secret": "secret"}, id="username-not-a-string"),
        pytest.param({"username": "a" * 65, "secret": "secret"}, id="long-username"),
        pytest.param({"username": "alice", "secret": "x" * 513}, id="long-secret"),
    ],
)
def test_an_invalid_session_body_returns_422(session_factory, body):
    with _make_client(session_factory) as client:
        response = client.post(
            SESSION_PATH,
            json=body,
            headers={"X-API-Key": TEST_API_KEY},
        )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert "set-cookie" not in response.headers


def test_sign_out_clears_the_cookie_and_further_calls_are_refused(session_factory):
    _create_tester(session_factory)

    with _make_client(session_factory) as client:
        login = client.post(
            SESSION_PATH,
            json={"username": "alice", "secret": "tester-secret"},
            headers={"X-API-Key": TEST_API_KEY},
        )
        assert login.status_code == 200
        assert client.get(SESSION_PATH, headers={"X-API-Key": TEST_API_KEY}).status_code == 200

        response = client.delete(SESSION_PATH, headers={"X-API-Key": TEST_API_KEY})

        assert response.status_code == 204
        assert response.content == b""
        header = response.headers["set-cookie"].lower()
        assert f"{SESSION_COOKIE_NAME}=" in header
        assert "max-age=0" in header
        state = client.get(SESSION_PATH, headers={"X-API-Key": TEST_API_KEY})
        assert state.status_code == 401
        assert state.json()["error"]["message"] == "Invalid or missing demo session"

        again = client.delete(SESSION_PATH, headers={"X-API-Key": TEST_API_KEY})
        assert again.status_code == 204


def test_a_missing_forged_or_expired_cookie_is_refused(session_factory):
    _create_tester(session_factory)
    expired = create_session_token(
        "alice",
        TEST_DEMO_SECRET,
        now=FIXED_NOW - timedelta(seconds=SESSION_TTL_SECONDS + 1),
    )
    forged = create_session_token("alice", "another-secret", now=FIXED_NOW)
    malformed = "not-a-token"

    for token in (None, expired, forged, malformed):
        headers = {"X-API-Key": TEST_API_KEY}
        if token is not None:
            headers["Cookie"] = f"{SESSION_COOKIE_NAME}={token}"
        with _make_client(session_factory) as client:
            response = client.get(SESSION_PATH, headers=headers)
            assert response.status_code == 401
            assert response.json() == {
                "error": {
                    "code": "unauthorized",
                    "message": "Invalid or missing demo session",
                }
            }


def test_session_revocation_and_suspension_take_effect_immediately(session_factory):
    tester = _create_tester(session_factory)

    with _make_client(session_factory) as client:
        assert (
            client.post(
                SESSION_PATH,
                json={"username": "alice", "secret": "tester-secret"},
                headers={"X-API-Key": TEST_API_KEY},
            ).status_code
            == 200
        )

        _update_tester(session_factory, tester.id, suspended_at=FIXED_NOW)
        state = client.get(SESSION_PATH, headers={"X-API-Key": TEST_API_KEY})
        assert state.status_code == 200
        assert state.json()["status"] == "suspended"
        assert state.json()["notice"] == "Demo access is suspended"

        _update_tester(session_factory, tester.id, suspended_at=None)
        state = client.get(SESSION_PATH, headers={"X-API-Key": TEST_API_KEY})
        assert state.status_code == 200
        assert state.json() == {"username": "alice", "status": "active"}

        _update_tester(session_factory, tester.id, revoked_at=FIXED_NOW)
        revoked = client.get(SESSION_PATH, headers={"X-API-Key": TEST_API_KEY})
        assert revoked.status_code == 401
        assert revoked.json()["error"]["message"] == "Invalid or missing demo session"


def test_demo_routes_require_the_service_api_key_and_a_session(session_factory):
    _create_tester(session_factory)

    with _make_client(session_factory) as client:
        response = client.post(
            SESSION_PATH,
            json={"username": "alice", "secret": "tester-secret"},
        )
        assert response.status_code == 401
        assert response.json() == {
            "error": {"code": "unauthorized", "message": "Invalid or missing API key"}
        }

        login = client.post(
            SESSION_PATH,
            json={"username": "alice", "secret": "tester-secret"},
            headers={"X-API-Key": TEST_API_KEY},
        )
        assert login.status_code == 200
        without_key = client.get(SESSION_PATH)
        assert without_key.status_code == 401
        assert without_key.json()["error"]["message"] == "Invalid or missing API key"

    with _make_client(session_factory) as client:
        with_key_only = client.get(SESSION_PATH, headers={"X-API-Key": TEST_API_KEY})
        assert with_key_only.status_code == 401
        assert with_key_only.json()["error"]["message"] == "Invalid or missing demo session"


def test_the_demo_api_fails_closed_without_a_session_secret(session_factory):
    _create_tester(session_factory)

    with _make_client(session_factory, secret="") as client:
        post = client.post(
            SESSION_PATH,
            json={"username": "alice", "secret": "tester-secret"},
            headers={"X-API-Key": TEST_API_KEY},
        )
        get = client.get(
            SESSION_PATH,
            headers={
                "X-API-Key": TEST_API_KEY,
                "Cookie": f"{SESSION_COOKIE_NAME}=anything",
            },
        )
        delete = client.delete(SESSION_PATH, headers={"X-API-Key": TEST_API_KEY})
        health = client.get("/health")

    expected_error = {
        "error": {
            "code": "service_unavailable",
            "message": "Service temporarily unavailable",
        }
    }
    for response in (post, get, delete):
        assert response.status_code == 503
        assert response.json() == expected_error
    assert health.status_code == 200


def test_the_session_token_round_trip_and_bounds():
    token = create_session_token("alice", TEST_DEMO_SECRET, now=FIXED_NOW)

    assert read_session_token(token, TEST_DEMO_SECRET, now=FIXED_NOW) == "alice"
    assert (
        read_session_token(
            token, TEST_DEMO_SECRET, now=FIXED_NOW + timedelta(seconds=SESSION_TTL_SECONDS - 1)
        )
        == "alice"
    )
    assert (
        read_session_token(
            token, TEST_DEMO_SECRET, now=FIXED_NOW + timedelta(seconds=SESSION_TTL_SECONDS)
        )
        is None
    )
    assert read_session_token(token, "another-secret", now=FIXED_NOW) is None
    assert read_session_token(token + "x", TEST_DEMO_SECRET, now=FIXED_NOW) is None
    assert read_session_token("", TEST_DEMO_SECRET, now=FIXED_NOW) is None
    assert read_session_token("a.b", TEST_DEMO_SECRET, now=FIXED_NOW) is None
    assert read_session_token(token, "", now=FIXED_NOW) is None


def test_the_fifth_consecutive_failure_blocks_the_username(
    session_factory, caplog
):
    _create_tester(session_factory)
    clock = {"now": 0.0}
    throttle = SignInThrottle(clock=lambda: clock["now"])

    with _make_client(session_factory, throttle=throttle) as client, caplog.at_level(
        logging.INFO, logger=LOG_LOGGER
    ):
        for _ in range(THROTTLE_FAILURE_LIMIT):
            response = _sign_in(client, secret="wrong-secret")
            assert response.status_code == 401
            assert (
                response.json()["error"]["message"] == "Invalid demo credentials"
            )

        # blocked: even the correct key answers the same 401 and sets no cookie
        blocked = _sign_in(client)
        assert blocked.status_code == 401
        assert blocked.json()["error"]["message"] == "Invalid demo credentials"
        assert "set-cookie" not in blocked.headers
        # the blocked attempt never reaches verification and leaves no record
        assert len(_sign_in_records(caplog)) == THROTTLE_FAILURE_LIMIT

        # further attempts inside the block do not extend it
        clock["now"] = 60.0
        assert _sign_in(client).status_code == 401

        # 15 minutes after the fifth failure the username verifies normally
        clock["now"] = THROTTLE_BLOCK_SECONDS
        response = _sign_in(client)
        assert response.status_code == 200
        assert response.json() == {"username": "alice", "status": "active"}


def test_a_successful_sign_in_resets_the_throttle_count(session_factory):
    _create_tester(session_factory)
    throttle = SignInThrottle()

    with _make_client(session_factory, throttle=throttle) as client:
        for _ in range(THROTTLE_FAILURE_LIMIT - 1):
            assert _sign_in(client, secret="wrong-secret").status_code == 401
        assert _sign_in(client).status_code == 200

        for _ in range(THROTTLE_FAILURE_LIMIT - 1):
            assert _sign_in(client, secret="wrong-secret").status_code == 401
        assert _sign_in(client).status_code == 200


def test_the_distinguishable_expired_refusal_does_not_count_as_a_failure(
    session_factory,
):
    _create_tester(session_factory, expires_at=FIXED_NOW - timedelta(seconds=1))
    throttle = SignInThrottle()

    with _make_client(session_factory, throttle=throttle) as client:
        for _ in range(THROTTLE_FAILURE_LIMIT * 3):
            response = _sign_in(client)
            assert response.status_code == 401
            assert (
                response.json()["error"]["message"]
                == "Demo access period has expired"
            )


def test_the_throttle_bucket_uses_the_normalized_username(session_factory):
    _create_tester(session_factory)
    throttle = SignInThrottle()

    with _make_client(session_factory, throttle=throttle) as client:
        for _ in range(THROTTLE_FAILURE_LIMIT):
            assert (
                _sign_in(client, "  ALICE ", secret="wrong-secret").status_code == 401
            )

        blocked = _sign_in(client, "alice")
        assert blocked.status_code == 401
        assert blocked.json()["error"]["message"] == "Invalid demo credentials"


def test_every_verified_attempt_writes_one_sanitized_log_line(
    session_factory, caplog
):
    _create_tester(session_factory)

    with _make_client(session_factory) as client, caplog.at_level(
        logging.INFO, logger=LOG_LOGGER
    ):
        failed = _sign_in(
            client,
            secret="wrong-secret",
            address="203.0.113.7",
            user_agent="TestAgent/1.0",
        )
        ok = _sign_in(
            client, address="198.51.100.9", user_agent="OtherAgent/2.0"
        )

    assert failed.status_code == 401
    assert ok.status_code == 200
    records = _sign_in_records(caplog)
    assert len(records) == 2
    assert records[0].getMessage() == (
        'event=demo_sign_in username=alice outcome=failed '
        'ip=203.0.113.7 ua="TestAgent/1.0"'
    )
    assert records[1].getMessage() == (
        'event=demo_sign_in username=alice outcome=ok '
        'ip=198.51.100.9 ua="OtherAgent/2.0"'
    )
    # neither the submitted nor the stored secret reaches a log
    assert "tester-secret" not in caplog.text
    assert "wrong-secret" not in caplog.text


def test_the_log_line_truncates_the_user_agent(session_factory, caplog):
    _create_tester(session_factory)

    with _make_client(session_factory) as client, caplog.at_level(
        logging.INFO, logger=LOG_LOGGER
    ):
        response = _sign_in(client, user_agent="A" * 200)

    assert response.status_code == 200
    records = _sign_in_records(caplog)
    assert len(records) == 1
    assert f'ua="{"A" * 120}"' in records[0].getMessage()


def test_log_injection_is_neutralized(session_factory, caplog):
    _create_tester(session_factory)

    with _make_client(session_factory) as client, caplog.at_level(
        logging.INFO, logger=LOG_LOGGER
    ):
        response = _sign_in(
            client,
            "al\nice",
            secret="wrong-secret",
            user_agent="Agent/1.0\r\ninjected: yes",
        )

    assert response.status_code == 401
    records = _sign_in_records(caplog)
    assert len(records) == 1
    message = records[0].getMessage()
    assert "\n" not in message
    assert "\r" not in message
    # the line break is removed, so nothing can forge a second log line
    assert message == (
        'event=demo_sign_in username=alice outcome=failed '
        'ip=unknown ua="Agent/1.0injected: yes"'
    )


def test_requests_that_never_verify_credentials_leave_no_record(
    session_factory, caplog
):
    _create_tester(session_factory)

    with _make_client(session_factory) as client, caplog.at_level(
        logging.INFO, logger=LOG_LOGGER
    ):
        invalid = client.post(
            SESSION_PATH,
            json={"username": "alice"},
            headers={"X-API-Key": TEST_API_KEY},
        )
    with _make_client(session_factory, secret="") as client, caplog.at_level(
        logging.INFO, logger=LOG_LOGGER
    ):
        unavailable = _sign_in(client)

    assert invalid.status_code == 422
    assert unavailable.status_code == 503
    assert _sign_in_records(caplog) == []
