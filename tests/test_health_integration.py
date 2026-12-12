"""Tests of the health endpoints against the test database.

The client of this module trafficks with the real PostgreSQL: the readiness answer is
produced by the probe that runs against it, not by a stub.
"""


def test_liveness_answers_ok(database_client):
    response = database_client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_answers_ready_for_the_test_database(database_client):
    response = database_client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "connected"}
