"""Alembic environment of the service.

The connection string is read from the application settings, never from `alembic.ini`,
so that a migration touches exactly the database the service talks to and no secret is
committed. The offline mode is what makes the schema checkable without a database server.
"""

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import create_engine

import app.models.demo_model_interaction  # noqa: F401  (registers the table)
import app.models.demo_tester  # noqa: F401  (registers the table on the metadata)
import app.models.research  # noqa: F401  (registers the table on the metadata)
from app.core.config import get_settings
from app.models.base import Base

config = context.config

target_metadata = Base.metadata


def _database_url() -> str:
    """Return the connection string of the service."""
    return get_settings().database_url.get_secret_value()


def run_migrations_offline() -> None:
    """Emit the SQL of the migrations without connecting to a database."""
    context.configure(
        url=_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run the migrations against the configured database."""
    connectable = create_engine(_database_url(), poolclass=pool.NullPool)

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()

    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
