"""Tests of the research endpoints.

The service dependency is replaced with an in-memory fake, so that these tests prove the
HTTP contract without a database. The queries themselves are covered by the repository
tests.
"""

import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.api.v1.research import get_research_service
from app.core.config import Settings, get_settings
from app.main import create_app
from app.models.research import Research

RESEARCH_PATH = "/api/v1/research"
TEST_API_KEY = "key-of-the-test"


class FakeService:
    """A service that keeps its records in memory."""

    def __init__(self) -> None:
        self.stored: list[Research] = []
        self.created: list[tuple[str, str]] = []
        self.bounds: list[tuple[int, int]] = []

    def create(self, title: str, task: str) -> Research:
        self.created.append((title, task))
        now = datetime.now(UTC)
        record = Research(title=title, task=task)
        record.id = uuid.uuid4()
        record.status = "created"
        record.created_at = now
        record.updated_at = now
        self.stored.append(record)
        return record

    def get(self, research_id: uuid.UUID) -> Research | None:
        return next((record for record in self.stored if record.id == research_id), None)

    def list(self, limit: int, offset: int) -> tuple[list[Research], int]:
        self.bounds.append((limit, offset))
        ordered = sorted(self.stored, key=lambda record: record.created_at, reverse=True)
        return ordered[offset : offset + limit], len(ordered)

    def delete(self, research_id: uuid.UUID) -> bool:
        record = self.get(research_id)
        if record is None:
            return False
        self.stored.remove(record)
        return True


@pytest.fixture
def api() -> Iterator[tuple[TestClient, FakeService]]:
    application = create_app()
    service = FakeService()
    application.dependency_overrides[get_settings] = lambda: Settings(api_key=TEST_API_KEY)
    application.dependency_overrides[get_research_service] = lambda: service
    with TestClient(application) as client:
        client.headers["X-API-Key"] = TEST_API_KEY
        yield client, service


def test_a_research_is_created(api):
    client, _ = api

    response = client.post(
        RESEARCH_PATH,
        json={"title": "History of Prague", "task": "Research the history of Prague"},
    )

    assert response.status_code == 201
    body = response.json()
    assert uuid.UUID(body["id"])
    assert body["title"] == "History of Prague"
    assert body["task"] == "Research the history of Prague"
    assert body["status"] == "created"
    assert body["created_at"] and body["updated_at"]
    assert body["created_at"] <= body["updated_at"]


def test_the_created_values_reach_the_service_trimmed(api):
    client, service = api

    client.post(RESEARCH_PATH, json={"title": "  History of Prague  ", "task": " task "})

    assert service.created == [("History of Prague", "task")]


def test_an_empty_list_is_an_empty_page(api):
    client, _ = api

    response = client.get(RESEARCH_PATH)

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "limit": 20, "offset": 0}


def test_a_page_reports_the_records_the_total_and_the_bounds(api):
    client, service = api
    service.stored = [_record("Oldest", seconds=1), _record("Newest", seconds=3)]

    response = client.get(RESEARCH_PATH, params={"limit": 1, "offset": 0})

    body = response.json()
    assert response.status_code == 200
    assert [item["title"] for item in body["items"]] == ["Newest"]
    assert body["total"] == 2
    assert (body["limit"], body["offset"]) == (1, 0)
    assert service.bounds == [(1, 0)]


def test_the_page_is_ordered_from_newest_to_oldest(api):
    client, service = api
    service.stored = [
        _record("Oldest", seconds=1),
        _record("Newest", seconds=3),
        _record("Middle", seconds=2),
    ]

    response = client.get(RESEARCH_PATH)

    assert [item["title"] for item in response.json()["items"]] == [
        "Newest",
        "Middle",
        "Oldest",
    ]


def test_an_existing_record_is_returned(api):
    client, service = api
    record = _record("History of Prague", seconds=1)
    service.stored = [record]

    response = client.get(f"{RESEARCH_PATH}/{record.id}")

    assert response.status_code == 200
    assert response.json()["id"] == str(record.id)


def test_an_unknown_record_answers_not_found(api):
    client, _ = api

    response = client.get(f"{RESEARCH_PATH}/{uuid.uuid4()}")

    assert response.status_code == 404


def test_an_existing_record_is_deleted(api):
    client, service = api
    record = _record("History of Prague", seconds=1)
    service.stored = [record]

    response = client.delete(f"{RESEARCH_PATH}/{record.id}")

    assert response.status_code == 204
    assert response.content == b""
    assert service.stored == []
    assert client.get(f"{RESEARCH_PATH}/{record.id}").status_code == 404


def test_deleting_an_unknown_record_answers_not_found(api):
    client, _ = api

    response = client.delete(f"{RESEARCH_PATH}/{uuid.uuid4()}")

    assert response.status_code == 404


@pytest.mark.parametrize(
    "body",
    [
        {"title": "   ", "task": "Research the history of Prague"},
        {"title": "History of Prague", "task": ""},
        {"title": "History of Prague"},
        {"title": "a" * 256, "task": "Research the history of Prague"},
    ],
)
def test_an_invalid_body_is_rejected_and_nothing_is_stored(api, body):
    client, service = api

    response = client.post(RESEARCH_PATH, json=body)

    assert response.status_code == 422
    assert service.created == []
    assert service.stored == []


@pytest.mark.parametrize(
    "params",
    [{"limit": 0}, {"limit": 101}, {"offset": -1}],
)
def test_out_of_range_pagination_is_rejected(api, params):
    client, service = api

    response = client.get(RESEARCH_PATH, params=params)

    assert response.status_code == 422
    assert service.bounds == []


def test_a_malformed_identifier_is_rejected(api):
    client, _ = api

    response = client.get(f"{RESEARCH_PATH}/not-a-uuid")

    assert response.status_code == 422


def test_the_research_endpoints_do_not_answer_at_the_root(api):
    client, _ = api

    assert client.get("/research").status_code == 404
    assert client.post("/research", json={"title": "a", "task": "b"}).status_code == 404


def _record(title: str, seconds: int) -> Research:
    """Build a record with a known creation time."""
    record = Research(title=title, task="task")
    record.id = uuid.uuid4()
    record.status = "created"
    record.created_at = datetime(2026, 1, 1, 12, 0, seconds, tzinfo=UTC)
    record.updated_at = record.created_at + timedelta(seconds=1)
    return record
