"""Fixtures of the test suite."""

import logging

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.database import (
    clear_probe_engines,
    get_engine,
    get_session_factory,
)
from app.main import create_app

SETTINGS_ENV_VARS = (
    "APP_ENV",
    "APP_NAME",
    "API_V1_PREFIX",
    "DATABASE_URL",
    "API_KEY",
    "LOG_LEVEL",
)


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch, tmp_path):
    """Keep every test away from the environment of the developer.

    The tests must never read the local environment file and must never see a
    configured database, so that no test can reach the production database.
    """
    monkeypatch.chdir(tmp_path)
    for name in SETTINGS_ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
    get_engine.cache_clear()
    get_session_factory.cache_clear()
    clear_probe_engines()

    root_logger = logging.getLogger()
    previous_level = root_logger.level
    yield
    root_logger.setLevel(previous_level)
    get_settings.cache_clear()
    get_engine.cache_clear()
    get_session_factory.cache_clear()
    clear_probe_engines()


@pytest.fixture
def application():
    """A fresh application instance for one test."""
    return create_app()


@pytest.fixture
def client(application):
    """A test client bound to the application of the test."""
    with TestClient(application) as test_client:
        yield test_client
