"""Tests of the health endpoints."""

from app.core.config import Settings, get_settings

UNREACHABLE_URL = "postgresql+psycopg://user:password@127.0.0.1:1/database"


def test_the_liveness_endpoint_answers_ok(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_the_liveness_endpoint_does_not_depend_on_the_database(application, client):
    application.dependency_overrides[get_settings] = lambda: Settings(database_url=UNREACHABLE_URL)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_the_readiness_endpoint_reports_a_connected_database(application, client, monkeypatch):
    application.dependency_overrides[get_settings] = lambda: Settings(database_url=UNREACHABLE_URL)
    monkeypatch.setattr("app.api.v1.health.check_database", lambda database_url: True)

    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "connected"}


def test_the_readiness_endpoint_reports_an_unreachable_database(application, client):
    application.dependency_overrides[get_settings] = lambda: Settings(database_url=UNREACHABLE_URL)

    response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "not_ready", "database": "unavailable"}


def test_the_readiness_endpoint_reports_a_missing_database(application, client):
    application.dependency_overrides[get_settings] = lambda: Settings(database_url="")

    response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "not_ready", "database": "not_configured"}


def test_the_health_endpoints_are_not_served_under_the_versioned_prefix(client):
    assert client.get("/api/v1/health").status_code == 404
    assert client.get("/api/v1/health/ready").status_code == 404


def test_the_health_endpoints_need_no_api_key(client):
    assert client.get("/health").status_code == 200
    assert client.get("/health/ready").status_code == 503


def test_the_openapi_document_describes_the_health_endpoints(client):
    document = client.get("/openapi.json").json()

    assert "/health" in document["paths"]
    assert "/health/ready" in document["paths"]
