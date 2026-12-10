"""Database reachability of the service.

The module owns the connection string of the service. It starts with the probe
that the readiness endpoint uses and grows into the session layer and the models
with the database change of the stage.
"""

import threading

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import NullPool

CONNECT_TIMEOUT_SECONDS = 3
PROBE_TIMEOUT_SECONDS = 5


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
        # The database did not answer in time. The worker is left running and
        # ends when the database finally answers.
        return False

    return outcome[0] if outcome else False


def _probe_once(database_url: str) -> bool:
    """Open one connection, run a query and report whether it worked."""
    try:
        engine = _create_engine(database_url)
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        finally:
            engine.dispose()
    except SQLAlchemyError:
        return False

    return True


def _create_engine(database_url: str) -> Engine:
    """Build a one-shot engine for a single reachability check."""
    return create_engine(
        database_url,
        poolclass=NullPool,
        connect_args={"connect_timeout": CONNECT_TIMEOUT_SECONDS},
    )
