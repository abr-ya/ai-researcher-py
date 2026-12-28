"""Fixtures of the test suite.

The suite runs against an isolated PostgreSQL provided by
``docker/compose.test.yml``: the run refuses to start without ``TEST_DATABASE_URL``,
the schema is built by the production migrations, and every test starts from an empty
research table. The unit tests keep their in-memory fakes and SQLite, so a failure still
points at one layer.
"""

import logging
import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.database import (
    clear_probe_engines,
    get_engine,
    get_session,
    get_session_factory,
)
from app.main import create_app

ROOT = Path(__file__).resolve().parents[1]
TEST_DATABASE_VARIABLE = "TEST_DATABASE_URL"
TEST_API_KEY = "key-of-the-test"
TEST_DATABASE_HINT = (
    "The suite runs against the disposable PostgreSQL of docker/compose.test.yml: run "
    "`docker compose -f docker/compose.test.yml up -d` and export "
    "TEST_DATABASE_URL='postgresql+psycopg://research:research@127.0.0.1:5433/research_test'."
)

SETTINGS_ENV_VARS = (
    "APP_ENV",
    "APP_NAME",
    "API_V1_PREFIX",
    "DATABASE_URL",
    "API_KEY",
    "LOG_LEVEL",
    "LLM_ENABLED",
    "LLM_PROVIDER",
    "LLM_BASE_URL",
    "LLM_API_KEY",
    "LLM_MODEL",
    "LLM_TIMEOUT_SECONDS",
    "LLM_MAX_OUTPUT_TOKENS",
    "LLM_TEMPERATURE",
    "TMDB_ENABLED",
    "TMDB_BASE_URL",
    "TMDB_READ_ACCESS_TOKEN",
    "TMDB_TIMEOUT_SECONDS",
    "MATH_TUTOR_ENABLED",
    "MATH_TUTOR_DEMO_ALLOWED_ORIGIN",
    "DEMO_SESSION_SECRET",
    "DEMO_MODEL_SMOKE_ENABLED",
    "DEMO_MODEL_SMOKE_ALLOWED_ORIGIN",
    "DEMO_MODEL_SMOKE_PER_TESTER_LIMIT",
    "DEMO_MODEL_SMOKE_GLOBAL_LIMIT",
)


def pytest_configure(config: pytest.Config) -> None:
    """Stop the run before collection when no test database is configured.

    The gate reads the environment only, so a ``DATABASE_URL`` of the developer or a
    connection string in ``.env`` can never stand in for the test database.
    """
    if not os.environ.get(TEST_DATABASE_VARIABLE, "").strip():
        raise pytest.UsageError(f"{TEST_DATABASE_VARIABLE} is not set. {TEST_DATABASE_HINT}")


def _test_database_url() -> str:
    """Return the test connection string with the driver the project talks through."""
    raw = os.environ[TEST_DATABASE_VARIABLE].strip()
    return Settings(database_url=raw).database_url.get_secret_value()


@pytest.fixture(scope="session")
def test_engine() -> Iterator[Engine]:
    """The engine of the test database, whose schema is the migrated production schema.

    The sessions run in UTC, because PostgreSQL renders a ``timestamptz`` in the time zone
    of the session. Production (Neon) and the container of ``docker/compose.test.yml`` are in
    UTC, and the published contract shows the timestamps in UTC, so the test sessions are
    pinned to the same zone instead of inheriting the zone of whichever host runs the suite.
    """
    database_url = _test_database_url()
    _upgrade_to_head(database_url)
    engine = create_engine(
        database_url,
        pool_pre_ping=True,
        connect_args={"options": "-c timezone=UTC"},
    )
    try:
        yield engine
    finally:
        engine.dispose()


def _upgrade_to_head(database_url: str) -> None:
    """Bring the test database to the head of the revision chain.

    ``migrations/env.py`` takes the connection string from the application settings, so the
    test URL lives in ``DATABASE_URL`` for the duration of the upgrade and the cached settings
    are cleared on both sides of it.
    """
    previous = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = database_url
    get_settings.cache_clear()
    try:
        config = Config(str(ROOT / "alembic.ini"))
        config.set_main_option("script_location", str(ROOT / "migrations"))
        command.upgrade(config, "head")
    finally:
        if previous is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = previous
        get_settings.cache_clear()


@pytest.fixture(autouse=True)
def empty_research_table(test_engine: Engine) -> Iterator[None]:
    """Start and end every test with an empty research table.

    Truncation keeps ``alembic_version``, so the schema survives and only the records of the
    previous test go away. It runs for the unit tests too: one statement against a local
    container is cheap and isolation then does not depend on which test touches the database.
    """
    _truncate(test_engine)
    yield
    _truncate(test_engine)


def _truncate(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE TABLE research, demo_model_interactions, demo_testers"))


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch, tmp_path):
    """Keep every test away from the environment of the developer.

    The tests must never read the local environment file and must never see the
    production database, so a test that uses the settings sees empty values and a test that
    uses the real database gets it through the fixtures of this module.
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


@pytest.fixture
def api_headers() -> dict[str, str]:
    """The header of a request that knows the key of the test service."""
    return {"X-API-Key": TEST_API_KEY}


@pytest.fixture
def database_client(test_engine: Engine) -> Iterator[TestClient]:
    """A client whose requests read and write the migrated test database.

    The settings and the session dependency are overridden, so the requests reach the test
    engine while the process environment keeps pointing wherever it pointed before. No
    request can silently leave the test database.
    """
    session_factory = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)

    def test_session() -> Iterator[Session]:
        session = session_factory()
        try:
            yield session
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    application = create_app()
    application.dependency_overrides[get_settings] = lambda: Settings(
        api_key=TEST_API_KEY, database_url=_test_database_url()
    )
    application.dependency_overrides[get_session] = test_session

    with TestClient(application, raise_server_exceptions=False) as test_client:
        yield test_client
