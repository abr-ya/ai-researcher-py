"""Database reachability of the service.

The module owns the connection string of the service: the reachability probe of the
readiness endpoint, the engine of the process, the session factory and the session
dependency every request goes through.
"""

import threading
from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Connection, create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import get_settings

CONNECT_TIMEOUT_SECONDS = 3
PROBE_TIMEOUT_SECONDS = 5
PROBE_STATEMENT_TIMEOUT_MS = 2000
REQUEST_CONNECT_TIMEOUT_SECONDS = 10
REQUEST_POOL_TIMEOUT_SECONDS = 10
REQUEST_STATEMENT_TIMEOUT_MS = 5000


@lru_cache
def get_engine() -> Engine:
    """Return the engine of the process, built once from the settings.

    The engine is created on first use rather than at import time, so that importing the
    application never requires a connection string and a test can replace one. Pre-ping
    is on because the development database sleeps when it is idle: a pooled connection
    that died while nobody used it must not break the first request after the pause.

    Every transaction of the engine bounds its statements on the server: the transaction
    starts with SET LOCAL statement_timeout, so a statement that stalls is cancelled after
    the bound and the request fails instead of hanging. The setting is scoped to the
    transaction, so it cannot follow a pooled server connection to another client of the
    production transaction pooler, which rejects the same bound passed as a startup option.
    Connection establishment and the pre-ping round-trip happen before the transaction and
    are bounded by their own timeouts (connect_timeout and pool_timeout), not by the
    statement bound.
    """
    database_url = get_settings().database_url.get_secret_value()
    if not database_url:
        raise RuntimeError("DATABASE_URL is not configured")

    engine = create_engine(
        database_url,
        pool_pre_ping=True,
        pool_timeout=REQUEST_POOL_TIMEOUT_SECONDS,
        connect_args={"connect_timeout": REQUEST_CONNECT_TIMEOUT_SECONDS},
    )
    event.listen(engine, "begin", _apply_statement_bound)
    return engine


def _apply_statement_bound(connection: Connection) -> None:
    """Bound the statements of the transaction that is starting.

    SET LOCAL ends with the transaction, so the bound never outlives it on a pooled
    connection. The bound is delivered as SQL rather than as a startup option because the
    production pooler rejects a statement_timeout passed in `options`.
    """
    connection.exec_driver_sql(f"SET LOCAL statement_timeout = {REQUEST_STATEMENT_TIMEOUT_MS}")


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    """Return the session factory bound to the engine of the process."""
    return sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """Yield one session per request, rolled back on failure and always closed.

    The dependency does not commit: the transaction boundary belongs to the service
    operation that owns the change, so that a failure between two steps of one operation
    cannot leave half of it committed.
    """
    session = get_session_factory()()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def check_database(database_url: str, timeout: float = PROBE_TIMEOUT_SECONDS) -> bool:
    """Report whether the configured database accepts a connection.

    An empty URL means that no database is configured and is not an error: the
    database is simply not reachable. A URL that cannot be parsed or a database
    that does not answer within the deadline is reported the same way, so that
    the caller never has to distinguish the reasons.

    The deadline covers the whole attempt — the connection, the authentication
    and the query. The driver bounds the connection on its own, but a database
    that accepts the connection and never answers the query would otherwise hold
    the request open for as long as it likes.
    """
    if not database_url:
        return False

    outcome: list[bool] = []

    def probe() -> None:
        try:
            outcome.append(_probe_once(database_url))
        except Exception:  # the probe never propagates a failure
            outcome.append(False)

    worker = threading.Thread(target=probe, name="database-probe", daemon=True)
    worker.start()
    worker.join(timeout)

    if worker.is_alive():
        # The database did not answer in time. The worker is left running; the
        # driver's connect timeout and the statement timeout of the probe end it
        # shortly after the deadline.
        return False

    return outcome[0] if outcome else False


def _probe_once(database_url: str) -> bool:
    """Open one connection, run a query and report whether it worked."""
    try:
        engine = _get_probe_engine(database_url)
        with engine.connect() as connection:
            connection.exec_driver_sql(
                f"SET statement_timeout = {PROBE_STATEMENT_TIMEOUT_MS}"
            )
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return False

    return True


@lru_cache
def _get_probe_engine(database_url: str) -> Engine:
    """Build the probe engine of one connection string, once per process.

    The engine is cached because building it pays the initialisation of the
    PostgreSQL dialect — several catalog queries on the first connection — and a
    readiness check should not repeat that work on every call. NullPool still
    closes the connection when the probe returns, so no connection is held
    between checks and a sleeping database is not kept awake.
    """
    return create_engine(
        database_url,
        poolclass=NullPool,
        connect_args={"connect_timeout": CONNECT_TIMEOUT_SECONDS},
    )


def clear_probe_engines() -> None:
    """Forget every cached probe engine, so the next probe builds a fresh one."""
    _get_probe_engine.cache_clear()
