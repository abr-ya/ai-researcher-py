"""Tests of the API key authorization.

The settings dependency is replaced rather than the environment, so every case states the
key it runs with. The research service is replaced with an empty one, so these tests prove
the authorization in front of the endpoints and never reach a database.
"""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.api.v1.research import get_research_service
from app.core.config import Settings, get_settings
from app.core.security import API_KEY_HEADER_NAME, REJECTION_DETAIL
from app.main import create_app

CONFIGURED_KEY = "key-of-the-test"
RESEARCH_PATH = "/api/v1/research"
MOVIE_PATH = "/api/v1/movie-research"
UNREACHABLE_URL = "postgresql+psycopg://user:password@127.0.0.1:1/database"


class EmptyService:
    """A research service that answers an empty page and touches no database."""

    def list(self, limit: int, offset: int) -> tuple[list[object], int]:
        return [], 0


def _application(settings: Settings) -> TestClient:
    application = create_app()
    application.dependency_overrides[get_settings] = lambda: settings
    application.dependency_overrides[get_research_service] = lambda: EmptyService()
    return TestClient(application)


@pytest.fixture
def secured_api():
    """A service that runs with a configured key."""
    with _application(Settings(api_key=CONFIGURED_KEY)) as client:
        yield client


@pytest.fixture
def unconfigured_api():
    """A service that runs without a configured key."""
    with _application(Settings(api_key="")) as client:
        yield client


def test_the_configured_key_is_accepted(secured_api):
    response = secured_api.get(RESEARCH_PATH, headers={API_KEY_HEADER_NAME: CONFIGURED_KEY})

    assert response.status_code == 200
    assert response.json()["total"] == 0


def test_a_missing_header_is_rejected(secured_api):
    response = secured_api.get(RESEARCH_PATH)

    assert response.status_code == 401
    assert response.json() == {
        "error": {"code": "unauthorized", "message": REJECTION_DETAIL}
    }


def test_a_wrong_key_is_rejected(secured_api):
    response = secured_api.get(RESEARCH_PATH, headers={API_KEY_HEADER_NAME: "not-the-key"})

    assert response.status_code == 401


def test_a_key_that_differs_in_case_is_rejected(secured_api):
    response = secured_api.get(
        RESEARCH_PATH, headers={API_KEY_HEADER_NAME: CONFIGURED_KEY.upper()}
    )

    assert response.status_code == 401


def test_an_empty_header_is_rejected(secured_api):
    response = secured_api.get(RESEARCH_PATH, headers={API_KEY_HEADER_NAME: ""})

    assert response.status_code == 401


@pytest.mark.parametrize(
    "method,path",
    [
        ("get", RESEARCH_PATH),
        ("post", RESEARCH_PATH),
        ("get", f"{RESEARCH_PATH}/{uuid.uuid4()}"),
        ("delete", f"{RESEARCH_PATH}/{uuid.uuid4()}"),
        ("post", MOVIE_PATH),
    ],
)
def test_every_versioned_endpoint_needs_the_key(secured_api, method, path):
    if method == "post":
        payload = {"title": "The Matrix"} if path == MOVIE_PATH else {"title": "a", "task": "b"}
        response = secured_api.post(path, json=payload)
    else:
        response = getattr(secured_api, method)(path)

    assert response.status_code == 401


def test_an_unconfigured_service_rejects_a_request_without_a_key(unconfigured_api):
    response = unconfigured_api.get(RESEARCH_PATH)

    assert response.status_code == 401


def test_an_unconfigured_service_rejects_an_empty_key(unconfigured_api):
    response = unconfigured_api.get(RESEARCH_PATH, headers={API_KEY_HEADER_NAME: ""})

    assert response.status_code == 401


def test_an_unconfigured_service_rejects_any_key(unconfigured_api):
    response = unconfigured_api.get(
        RESEARCH_PATH, headers={API_KEY_HEADER_NAME: CONFIGURED_KEY}
    )

    assert response.status_code == 401


def test_the_health_endpoints_stay_open(unconfigured_api):
    assert unconfigured_api.get("/health").status_code == 200
    assert unconfigured_api.get("/health/ready").status_code == 503


def test_the_readiness_answer_depends_on_the_database_not_on_the_key():
    with _application(Settings(api_key="", database_url=UNREACHABLE_URL)) as client:
        response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "not_ready", "database": "unavailable"}


@pytest.mark.parametrize(
    "received",
    [
        pytest.param(None, id="missing"),
        pytest.param("wrong-key-of-the-client", id="wrong"),
    ],
)
def test_a_rejection_carries_no_part_of_either_value(secured_api, received):
    headers = {} if received is None else {API_KEY_HEADER_NAME: received}

    response = secured_api.get(RESEARCH_PATH, headers=headers)

    assert response.status_code == 401
    body = response.json()
    assert body["error"] == {"code": "unauthorized", "message": REJECTION_DETAIL}
    assert CONFIGURED_KEY not in response.text
    if received is not None:
        assert received not in response.text


def test_the_openapi_document_declares_the_key_header(secured_api):
    document = secured_api.get("/openapi.json").json()

    scheme = document["components"]["securitySchemes"]["APIKeyHeader"]
    assert (scheme["type"], scheme["in"], scheme["name"]) == (
        "apiKey",
        "header",
        API_KEY_HEADER_NAME,
    )
    assert document["paths"][RESEARCH_PATH]["get"]["security"] == [{"APIKeyHeader": []}]
    assert "security" not in document["paths"]["/health"]["get"]
