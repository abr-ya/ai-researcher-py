"""Tests of the error contract.

The research service is replaced with an in-memory fake, so every case proves the failure
mapping without a database. The two dependency failures are forced through routes added to
the test application, because they cannot be triggered by a valid request.
"""

import uuid
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as SQLAlchemyTimeoutError

from app.api.v1.research import get_research_service
from app.core.config import Settings, get_settings
from app.core.security import REJECTION_DETAIL
from app.main import create_app
from app.models.research import Research

RESEARCH_PATH = "/api/v1/research"
TEST_API_KEY = "key-of-the-test"
DATABASE_HOST = "10.11.12.13"


class FakeService:
    """A service that keeps one record in memory."""

    def __init__(self) -> None:
        now = datetime.now(UTC)
        record = Research(title="History of Prague", task="Research Prague")
        record.id = uuid.uuid4()
        record.status = "created"
        record.created_at = now
        record.updated_at = now
        self.record = record

    def create(self, title: str, task: str) -> Research:
        return self.record

    def get(self, research_id: uuid.UUID) -> Research | None:
        return self.record if research_id == self.record.id else None

    def list(self, limit: int, offset: int) -> tuple[list[Research], int]:
        return [self.record], 1

    def delete(self, research_id: uuid.UUID) -> bool:
        return research_id == self.record.id


@pytest.fixture
def api():
    """A client whose service configuration is complete and whose key is known."""
    application = create_app()
    service = FakeService()
    application.dependency_overrides[get_settings] = lambda: Settings(api_key=TEST_API_KEY)
    application.dependency_overrides[get_research_service] = lambda: service

    @application.get("/test/unexpected")
    def unexpected() -> None:
        raise RuntimeError("the secret of the failure")

    @application.get("/test/database")
    def database() -> None:
        raise OperationalError(
            "SELECT secret_column FROM secret_table",
            {},
            OSError(f"connection to {DATABASE_HOST} failed"),
        )

    @application.get("/test/pool-timeout")
    def pool_timeout() -> None:
        raise SQLAlchemyTimeoutError("QueuePool limit of size 5 overflow 10 reached")

    with TestClient(application, raise_server_exceptions=False) as client:
        yield client


def _assert_envelope(response, status_code: int, code: str) -> dict:
    assert response.status_code == status_code
    assert response.headers["content-type"].startswith("application/json")
    body = response.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == code
    assert isinstance(body["error"]["message"], str)
    return body["error"]


def test_a_missing_key_answers_the_envelope(api):
    error = _assert_envelope(api.get(RESEARCH_PATH), 401, "unauthorized")

    assert error["message"] == REJECTION_DETAIL


def test_a_missing_record_answers_the_envelope(api):
    error = _assert_envelope(
        api.get(f"{RESEARCH_PATH}/{uuid.uuid4()}", headers=_headers()), 404, "not_found"
    )

    assert error["message"] == "Research not found"


def test_an_unknown_route_answers_the_envelope(api):
    _assert_envelope(api.get("/api/v1/unknown", headers=_headers()), 404, "not_found")


def test_a_blank_title_answers_validation_details(api):
    error = _assert_envelope(
        api.post(
            RESEARCH_PATH,
            json={"title": "  ", "task": "Research Prague"},
            headers=_headers(),
        ),
        422,
        "validation_error",
    )

    assert error["details"] == [
        {"field": "title", "message": "title must not be blank"}
    ]


def test_every_invalid_field_is_named(api):
    error = _assert_envelope(
        api.post(RESEARCH_PATH, json={"title": "  ", "task": ""}, headers=_headers()),
        422,
        "validation_error",
    )

    assert {detail["field"] for detail in error["details"]} == {"title", "task"}


def test_the_details_carry_no_received_value(api):
    marker = "the-value-that-must-not-leak"
    response = api.post(
        RESEARCH_PATH,
        json={"title": marker + "x" * 255, "task": "Research Prague"},
        headers=_headers(),
    )
    error = _assert_envelope(response, 422, "validation_error")

    assert all(set(detail) == {"field", "message"} for detail in error["details"])
    assert marker not in response.text


def test_a_malformed_identifier_names_only_the_field(api):
    response = api.get(f"{RESEARCH_PATH}/not-a-uuid", headers=_headers())

    error = _assert_envelope(response, 422, "validation_error")
    assert error["details"] == [
        {"field": "research_id", "message": "Input should be a valid UUID"}
    ]
    assert "not-a-uuid" not in response.text


def test_a_body_that_is_not_json_is_a_bad_request(api):
    error = _assert_envelope(
        api.post(
            RESEARCH_PATH,
            content="{not json",
            headers={**_headers(), "Content-Type": "application/json"},
        ),
        400,
        "bad_request",
    )

    assert "details" not in error


def test_an_unexpected_failure_answers_a_fixed_body(api, caplog):
    response = api.get("/test/unexpected")

    error = _assert_envelope(response, 500, "internal_error")
    assert error["message"] == "Internal server error"
    assert "the secret of the failure" not in response.text
    assert "Traceback" not in response.text
    assert "the secret of the failure" in caplog.text


def test_a_database_failure_answers_service_unavailable(api):
    response = api.get("/test/database")

    error = _assert_envelope(response, 503, "service_unavailable")
    assert error["message"] == "Service temporarily unavailable"
    assert DATABASE_HOST not in response.text
    assert "secret_table" not in response.text


def test_a_pool_timeout_answers_service_unavailable(api):
    response = api.get("/test/pool-timeout")

    error = _assert_envelope(response, 503, "service_unavailable")
    assert error["message"] == "Service temporarily unavailable"
    assert "QueuePool" not in response.text


def test_an_unsupported_method_keeps_the_envelope(api):
    _assert_envelope(api.put(RESEARCH_PATH, headers=_headers()), 405, "http_error")


def test_a_successful_list_carries_no_envelope(api):
    response = api.get(RESEARCH_PATH, headers=_headers())

    assert response.status_code == 200
    assert "error" not in response.json()


def test_a_successful_delete_stays_bodyless(api):
    record_id = api.get(RESEARCH_PATH, headers=_headers()).json()["items"][0]["id"]

    response = api.delete(f"{RESEARCH_PATH}/{record_id}", headers=_headers())

    assert response.status_code == 204
    assert response.content == b""


def test_the_readiness_answer_keeps_its_status_body():
    application = create_app()
    application.dependency_overrides[get_settings] = lambda: Settings(api_key="")

    with TestClient(application) as client:
        response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "not_ready", "database": "not_configured"}


def _headers() -> dict[str, str]:
    return {"X-API-Key": TEST_API_KEY}
