"""Tests of the database reachability probe."""

import os
import socket
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

from app.core import database
from app.core.config import Settings, get_settings
from app.core.database import (
    CONNECT_TIMEOUT_SECONDS,
    PROBE_STATEMENT_TIMEOUT_MS,
    PROBE_TIMEOUT_SECONDS,
    REQUEST_POOL_TIMEOUT_SECONDS,
    REQUEST_STATEMENT_TIMEOUT_MS,
    check_database,
    get_engine,
    get_session_factory,
)

UNREACHABLE_URL = "postgresql+psycopg://user:password@127.0.0.1:1/database"
OTHER_UNREACHABLE_URL = "postgresql+psycopg://user:password@127.0.0.1:2/database"


def test_an_unconfigured_database_is_not_reachable():
    assert check_database("") is False


def test_an_unreachable_database_is_not_reachable():
    assert check_database(UNREACHABLE_URL) is False


def test_a_malformed_connection_string_is_not_reachable():
    assert check_database("not-a-connection-string") is False


def test_a_database_that_does_not_answer_is_not_reachable():
    """A database that accepts the connection and never answers is given up on.

    The driver bounds the connection phase on its own, so the probe gets a
    deadline that is shorter than the connection timeout: the probe has to end
    on its own deadline, over the whole attempt, and not on the connection
    timeout of the driver.
    """
    with _silent_database() as port:
        started = time.monotonic()
        reachable = check_database(
            f"postgresql+psycopg://user:password@127.0.0.1:{port}/database",
            timeout=1,
        )
        elapsed = time.monotonic() - started

    assert reachable is False
    assert elapsed < CONNECT_TIMEOUT_SECONDS


def test_the_probe_engine_is_built_once_per_connection_string(monkeypatch):
    """Repeated probes of one database reuse the engine and its dialect."""
    built = _record_engines(monkeypatch)

    assert check_database(UNREACHABLE_URL) is True
    assert check_database(UNREACHABLE_URL) is True

    assert len(built) == 1
    assert len(built[0].connections) == 2
    assert built[0].disposed is False


def test_a_different_connection_string_gets_its_own_engine(monkeypatch):
    built = _record_engines(monkeypatch)

    assert check_database(UNREACHABLE_URL) is True
    assert check_database(OTHER_UNREACHABLE_URL) is True
    assert check_database(UNREACHABLE_URL) is True

    assert [engine.url for engine in built] == [UNREACHABLE_URL, OTHER_UNREACHABLE_URL]


def test_an_unconfigured_database_builds_no_engine(monkeypatch):
    built = _record_engines(monkeypatch)

    assert check_database("") is False

    assert built == []


def test_the_probe_connection_is_bounded(monkeypatch):
    """The probe ends in the database too, not only in its own deadline."""
    built = _record_engines(monkeypatch)

    check_database(UNREACHABLE_URL)

    kwargs = built[0].kwargs
    assert kwargs["poolclass"] is NullPool
    assert kwargs["connect_args"]["connect_timeout"] == CONNECT_TIMEOUT_SECONDS
    statements = built[0].connections[0].statements
    assert f"SET statement_timeout = {PROBE_STATEMENT_TIMEOUT_MS}" in statements
    assert PROBE_STATEMENT_TIMEOUT_MS < PROBE_TIMEOUT_SECONDS * 1000


def test_the_request_engine_bounds_each_transaction(monkeypatch):
    """The production engine path sets the statement bound inside every transaction."""
    _point_at_test_database(monkeypatch)
    engine = get_engine()
    try:
        with engine.begin() as connection:
            reported = connection.execute(text("SHOW statement_timeout")).scalar()
    finally:
        engine.dispose()

    assert reported == _normalized_timeout(REQUEST_STATEMENT_TIMEOUT_MS)


def test_the_statement_bound_does_not_outlive_the_transaction(monkeypatch):
    """SET LOCAL ends with the transaction, so nothing leaks on a pooled connection."""
    _point_at_test_database(monkeypatch)
    engine = get_engine()
    plain = create_engine(_test_database_url())
    try:
        with engine.begin() as connection:
            connection.execute(text("SHOW statement_timeout"))
        with plain.connect() as connection:
            reported = connection.execute(text("SHOW statement_timeout")).scalar()
    finally:
        engine.dispose()
        plain.dispose()

    assert reported == "0"


def test_the_request_engine_carries_the_pool_timeout(monkeypatch):
    _point_at_test_database(monkeypatch)
    engine = get_engine()
    try:
        timeout = engine.pool.timeout()
    finally:
        engine.dispose()

    assert timeout == REQUEST_POOL_TIMEOUT_SECONDS


def _point_at_test_database(monkeypatch) -> None:
    """Point the production engine path at the disposable test database."""
    monkeypatch.setenv("DATABASE_URL", _test_database_url())
    get_settings.cache_clear()
    get_engine.cache_clear()
    get_session_factory.cache_clear()


def _test_database_url() -> str:
    raw = os.environ["TEST_DATABASE_URL"].strip()
    return Settings(database_url=raw).database_url.get_secret_value()


def _normalized_timeout(milliseconds: int) -> str:
    if milliseconds % 1000 == 0:
        return f"{milliseconds // 1000}s"
    return f"{milliseconds}ms"


class _RecordingConnection:
    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False

    def execute(self, statement):
        return None

    def exec_driver_sql(self, statement):
        self.statements.append(statement)
        return None


class _RecordingEngine:
    def __init__(self, url, **kwargs):
        self.url = url
        self.kwargs = kwargs
        self.connections: list[_RecordingConnection] = []
        self.disposed = False

    def connect(self):
        connection = _RecordingConnection()
        connection.statements = []
        self.connections.append(connection)
        return connection

    def dispose(self):
        self.disposed = True


def _record_engines(monkeypatch) -> list[_RecordingEngine]:
    """Replace the engine factory of the probe with a recorder and forget the cache."""
    database.clear_probe_engines()
    built: list[_RecordingEngine] = []

    def build(url, **kwargs):
        engine = _RecordingEngine(url, **kwargs)
        built.append(engine)
        return engine

    monkeypatch.setattr(database, "create_engine", build)
    return built


@contextmanager
def _silent_database() -> Iterator[int]:
    """Serve a local port that accepts connections and never answers them."""
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen()
    port = listener.getsockname()[1]

    def accept() -> None:
        accepted: list[socket.socket] = []
        while True:
            try:
                connection, _ = listener.accept()
            except OSError:
                return
            accepted.append(connection)

    worker = threading.Thread(target=accept, name="silent-database", daemon=True)
    worker.start()
    try:
        yield port
    finally:
        listener.close()
