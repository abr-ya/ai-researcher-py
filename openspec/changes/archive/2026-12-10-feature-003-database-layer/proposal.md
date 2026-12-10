# Proposal

## Why

The readiness probe can open a connection, but the service still has nowhere to keep a
Research record and no way to change its schema. The CRUD API of `feature-004` has nothing
to read or write until the model, the session layer and the migration path exist, so this
change unblocks the rest of MVP 0.1.

## What Changes

- Add `app/models/base.py` — the declarative base of the project and the constraint naming
  convention every table uses, so that migrations can name and drop a constraint reliably.
- Add `app/models/research.py` — the `Research` model of `docs/MVP_0.1.md` §6: an
  application-generated UUID primary key, `title` `VARCHAR(255)`, `task` `TEXT`, `status`
  `VARCHAR(30)` starting as `created`, and `created_at` / `updated_at` timestamps with a
  time zone, kept in UTC. Non-empty `title` and `task` are enforced by check constraints,
  and `updated_at` is refreshed whenever the record changes.
- Extend `app/core/database.py` — a process-wide engine built from the configured
  `DATABASE_URL`, a session factory, and a `get_session` FastAPI dependency that yields one
  session per request, rolls the transaction back on an error and always closes the session.
  The existing readiness probe stays as it is: it keeps its own short-lived connection and
  never borrows the pooled engine.
- Add Alembic to the repository — `alembic.ini`, `migrations/env.py` that takes the
  connection string from the settings and never from the file, `migrations/script.py.mako`
  and the first revision, which creates the `research` table.
- Add tests that need no PostgreSQL server: the model definition, the session lifecycle
  against an in-memory database, and the parity between the first migration and the model
  metadata through Alembic's offline SQL.
- **Out of scope**: the repository, service and API layers and the `/api/v1` router
  (`feature-004`), the API key (`feature-005`), the structured error body (`feature-006`),
  the isolated test database and the cross-cutting suite (`feature-007`), the Docker image
  (`feature-008`) and CI (`feature-009`). No endpoint is mounted by this change, and no
  status other than `created` is introduced.

**Affected layers**: `db`, `docs`.

## Capabilities

### New Capabilities

- `research-persistence`: what a stored Research record is — the fields and their types, the
  required non-empty values, the initial status and the UTC timestamps.
- `database-access`: how the service reaches PostgreSQL — a session per request that is
  closed afterwards, a transaction that is not left open by an error, and the rule that the
  schema changes only through migrations and never through `create_all()` at startup.

### Modified Capabilities

None. The readiness behavior, the settings contract and the developer environment keep their
published requirements: this change adds no setting, no endpoint and no change to the health
answers.

## Impact

- New modules: `app/models/base.py`, `app/models/research.py`, `migrations/`, `alembic.ini`
  and the test modules of this change; `app/core/database.py` grows the engine, the session
  factory and the dependency next to the existing probe.
- No new dependency: `alembic`, `sqlalchemy` and `psycopg` are already declared, so
  `uv.lock` does not change.
- The first migration creates one table, `research`, in the development database. No data is
  migrated and nothing is dropped.
- No HTTP surface changes: the service answers exactly the endpoints it answered before, and
  the OpenAPI document stays as it is.
