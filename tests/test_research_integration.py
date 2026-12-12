"""The published research contract exercised against the test database.

Every test goes through the real router, service and repository of an application whose
session points at the migrated test database, so the PostgreSQL column types, the check
constraints and the transaction lifecycle are part of what the assertions prove.
"""

import time
import uuid

import pytest
from sqlalchemy import text

RESEARCH_PATH = "/api/v1/research"


def _create(
    client,
    api_headers: dict[str, str],
    title: str = "History of Prague",
    task: str = "Research Prague",
) -> dict:
    response = client.post(RESEARCH_PATH, json={"title": title, "task": task}, headers=api_headers)
    assert response.status_code == 201
    return response.json()


def _titles(response) -> list[str]:
    return [item["title"] for item in response.json()["items"]]


def test_a_created_record_is_stored_in_postgresql(database_client, test_engine, api_headers):
    created = _create(database_client, api_headers)

    with test_engine.connect() as connection:
        stored = connection.execute(
            text("SELECT title, task, status FROM research WHERE id = :id"),
            {"id": created["id"]},
        ).one()

    assert stored.title == "History of Prague"
    assert stored.task == "Research Prague"
    assert stored.status == "created"


def test_the_create_body_is_the_stored_record(database_client, api_headers):
    body = {
        "title": "History of Prague",
        "task": "Research the history of Prague",
    }

    response = database_client.post(RESEARCH_PATH, json=body, headers=api_headers)

    assert response.status_code == 201
    created = response.json()
    assert uuid.UUID(created["id"])
    assert created["title"] == "History of Prague"
    assert created["task"] == "Research the history of Prague"
    assert created["status"] == "created"
    assert created["created_at"] <= created["updated_at"]


def test_the_stored_values_are_trimmed(database_client, api_headers):
    created = _create(database_client, api_headers, title="  History of Prague  ", task=" task ")

    assert (created["title"], created["task"]) == ("History of Prague", "task")


def test_an_existing_record_is_returned(database_client, api_headers):
    created = _create(database_client, api_headers)

    response = database_client.get(f"{RESEARCH_PATH}/{created['id']}", headers=api_headers)

    assert response.status_code == 200
    assert response.json() == created


def test_a_missing_record_answers_the_error_envelope(database_client, api_headers):
    response = database_client.get(f"{RESEARCH_PATH}/{uuid.uuid4()}", headers=api_headers)

    assert response.status_code == 404
    assert response.json()["error"] == {
        "code": "not_found",
        "message": "Research not found",
    }


def test_a_malformed_identifier_is_a_validation_error(database_client, api_headers):
    response = database_client.get(f"{RESEARCH_PATH}/not-a-uuid", headers=api_headers)

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"] == [{"field": "research_id", "message": "Input should be a valid UUID"}]
    assert "not-a-uuid" not in response.text


def test_an_empty_table_is_an_empty_page(database_client, api_headers):
    response = database_client.get(RESEARCH_PATH, headers=api_headers)

    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "limit": 20, "offset": 0}


def test_the_page_is_ordered_from_newest_to_oldest(database_client, api_headers):
    for title in ("Oldest", "Middle", "Newest"):
        _create(database_client, api_headers, title=title)
        time.sleep(0.01)

    response = database_client.get(RESEARCH_PATH, headers=api_headers)

    assert _titles(response) == ["Newest", "Middle", "Oldest"]


def test_the_page_reports_the_total_and_the_requested_bounds(database_client, api_headers):
    for title in ("First", "Second", "Third"):
        _create(database_client, api_headers, title=title)
        time.sleep(0.01)

    first_page = database_client.get(
        RESEARCH_PATH, params={"limit": 2, "offset": 0}, headers=api_headers
    )
    second_page = database_client.get(
        RESEARCH_PATH, params={"limit": 2, "offset": 2}, headers=api_headers
    )

    assert _titles(first_page) == ["Third", "Second"]
    assert first_page.json()["total"] == 3
    assert (first_page.json()["limit"], first_page.json()["offset"]) == (2, 0)
    assert _titles(second_page) == ["First"]
    assert second_page.json()["total"] == 3


def test_an_existing_record_is_deleted(database_client, api_headers):
    created = _create(database_client, api_headers)

    response = database_client.delete(f"{RESEARCH_PATH}/{created['id']}", headers=api_headers)

    assert response.status_code == 204
    assert response.content == b""
    assert (
        database_client.get(f"{RESEARCH_PATH}/{created['id']}", headers=api_headers).status_code
        == 404
    )
    assert database_client.get(RESEARCH_PATH, headers=api_headers).json()["total"] == 0


def test_deleting_a_missing_record_answers_the_error_envelope(database_client, api_headers):
    response = database_client.delete(f"{RESEARCH_PATH}/{uuid.uuid4()}", headers=api_headers)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


@pytest.mark.parametrize(
    "body",
    [
        {"title": "   ", "task": "Research Prague"},
        {"title": "History of Prague", "task": ""},
        {"title": "History of Prague"},
        {"title": "a" * 256, "task": "Research Prague"},
    ],
)
def test_an_invalid_body_is_rejected_and_nothing_is_stored(database_client, api_headers, body):
    response = database_client.post(RESEARCH_PATH, json=body, headers=api_headers)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert database_client.get(RESEARCH_PATH, headers=api_headers).json()["total"] == 0


@pytest.mark.parametrize(
    "params",
    [{"limit": 0}, {"limit": 101}, {"offset": -1}],
)
def test_out_of_range_pagination_is_rejected(database_client, api_headers, params):
    response = database_client.get(RESEARCH_PATH, params=params, headers=api_headers)

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] in {"limit", "offset"}


def test_a_body_that_is_not_json_is_a_bad_request(database_client, api_headers):
    response = database_client.post(
        RESEARCH_PATH,
        content="{not json",
        headers={**api_headers, "Content-Type": "application/json"},
    )

    assert response.status_code == 400
    assert response.json()["error"] == {
        "code": "bad_request",
        "message": "Malformed request body",
    }


@pytest.mark.parametrize(
    "headers",
    [
        pytest.param(None, id="missing"),
        pytest.param({"X-API-Key": "not-the-key"}, id="wrong"),
    ],
)
def test_a_rejected_write_stores_nothing(database_client, api_headers, headers):
    response = database_client.post(
        RESEARCH_PATH,
        json={"title": "History of Prague", "task": "Research Prague"},
        headers=headers,
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"
    assert database_client.get(RESEARCH_PATH, headers=api_headers).json()["total"] == 0


def test_a_rejected_delete_removes_nothing(database_client, api_headers):
    created = _create(database_client, api_headers)

    rejected = database_client.delete(f"{RESEARCH_PATH}/{created['id']}")
    stored = database_client.get(f"{RESEARCH_PATH}/{created['id']}", headers=api_headers)

    assert rejected.status_code == 401
    assert stored.status_code == 200


def test_the_configured_key_opens_the_contract(database_client, api_headers):
    created = _create(database_client, api_headers)

    response = database_client.get(RESEARCH_PATH, headers=api_headers)

    assert response.status_code == 200
    assert response.json()["items"] == [created]
