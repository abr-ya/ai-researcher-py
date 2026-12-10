"""Tests of the database reachability probe."""

import socket
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager

from app.core.database import CONNECT_TIMEOUT_SECONDS, check_database

UNREACHABLE_URL = "postgresql+psycopg://user:password@127.0.0.1:1/database"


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
