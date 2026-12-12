# Proposal

## Why

The suite never touches PostgreSQL. The API tests replace the service with an in-memory fake,
the repository and session tests run on SQLite, and the migration tests only render SQL
offline. PostgreSQL-specific behavior — the `UUID` column, `TIMESTAMPTZ`, the check
constraints, psycopg decoding and the real session lifecycle — is therefore untested, and a
regression there reaches production unseen. `docs/MVP_0.1.md` §11 requires the suite to run
against a local PostgreSQL container, to take its connection string from `TEST_DATABASE_URL`
and to refuse to start without it, so that a test run can never fall back to the production
database.

## What Changes

- Add `docker/compose.test.yml`: one disposable PostgreSQL service with a health check and a
  `tmpfs` data directory, so removing the project removes the data.
- Make the test session read `TEST_DATABASE_URL`; when it is absent the run stops with a clear
  message instead of running without a database or using `DATABASE_URL`.
- Build the schema of the test database from the same Alembic migrations as production, and
  truncate the tables between tests.
- Add an integration suite that drives the real application over HTTP against the test
  database: health and readiness, create/list/get/delete, ordering, pagination, validation,
  the security matrix and the error envelope.
- Keep the existing unit tests, which stay database-free on SQLite and fakes.
- Document the test database — the container, `TEST_DATABASE_URL`, the run commands — in
  `README.md` and `AGENTS.md`.

**Out of scope**: CI wiring (`feature-009`), the Docker image of the service (`feature-008`),
load or performance tests, coverage thresholds, and any API or schema change.

**Affected layers**: `db`, `research`, `docs` (test infrastructure).

## Capabilities

### New Capabilities

- `test-environment`: the gate on `TEST_DATABASE_URL`, the schema built by migrations, the
  clean state between tests and the disposable container that provides the database.

### Modified Capabilities

None. Neither the API contract nor the persisted schema changes.

## Impact

- `docker/compose.test.yml` (new).
- `tests/conftest.py`: the session gate, the migrated engine, the truncation fixture and a
  client bound to the test database.
- `tests/test_research_integration.py`, `tests/test_health_integration.py` (new): the matrix
  over the real PostgreSQL.
- `README.md`, `AGENTS.md`, `.env.example`: the test database and its commands.
- `tests/test_research_api.py` and the other unit tests: unchanged behavior, still no database.
