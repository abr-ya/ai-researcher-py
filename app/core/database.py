"""Database reachability of the service.

The module owns the connection string of the service. It starts with the probe
that the readiness endpoint uses and grows into the session layer and the models
with the database change of the stage.
"""

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import NullPool

CONNECT_TIMEOUT_SECONDS = 3


def check_database(database_url: str) -> bool:
    """Report whether the configured database accepts a connection.

    An empty URL means that no database is configured and is not an error: the
    database is simply not reachable. A URL that cannot be parsed or a database
    that does not answer within the timeout is reported the same way, so that
    the caller never has to distinguish the reasons.
    """
    if not database_url:
        return False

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
