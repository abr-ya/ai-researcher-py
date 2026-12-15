"""End-to-end checks of the bounded database calls of a request."""

import os
import time

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core import database
from app.core.config import Settings, get_settings
from app.core.database import get_engine, get_session_factory
from app.main import create_app

TEST_API_KEY = "key-of-the-test"
STALLED_STATEMENT_BOUND_MS = 200


def test_a_stalled_statement_answers_service_unavailable(test_engine, monkeypatch):
    """A statement blocked by another transaction is cancelled within the bound.

    The request goes through the production engine path: only the environment changes —
    the settings point at the disposable test database and the statement bound is
    shortened — so the real get_session, get_engine and error handlers are exercised.
    """
    _point_at_test_database(monkeypatch)
    monkeypatch.setenv("API_KEY", TEST_API_KEY)
    monkeypatch.setattr(database, "REQUEST_STATEMENT_TIMEOUT_MS", STALLED_STATEMENT_BOUND_MS)
    get_settings.cache_clear()
    get_engine.cache_clear()
    get_session_factory.cache_clear()

    application = create_app()
    headers = {"X-API-Key": TEST_API_KEY}
    try:
        with TestClient(application, raise_server_exceptions=False) as client:
            with test_engine.connect() as locker:
                transaction = locker.begin()
                try:
                    locker.execute(text("LOCK TABLE research IN ACCESS EXCLUSIVE MODE"))
                    started = time.monotonic()
                    response = client.get("/api/v1/research", headers=headers)
                    elapsed = time.monotonic() - started
                finally:
                    transaction.rollback()

            assert response.status_code == 503
            assert response.json()["error"]["code"] == "service_unavailable"
            assert elapsed < 5

            recovered = client.get("/api/v1/research", headers=headers)
            assert recovered.status_code == 200
    finally:
        get_engine().dispose()
        get_settings.cache_clear()
        get_engine.cache_clear()
        get_session_factory.cache_clear()


def _point_at_test_database(monkeypatch) -> None:
    raw = os.environ["TEST_DATABASE_URL"].strip()
    url = Settings(database_url=raw).database_url.get_secret_value()
    monkeypatch.setenv("DATABASE_URL", url)
