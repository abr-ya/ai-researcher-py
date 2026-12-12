# Tasks

## 1. Disposable database

- [x] 1.1 Add `docker/compose.test.yml` with one PostgreSQL service, a `pg_isready` health
      check, host port `5433` and a `tmpfs` data directory, and verify that the file parses as
      YAML and that the image tag exists
- [x] 1.2 Document the container start and stop commands next to the suite

## 2. Gate and fixtures

- [x] 2.1 Make `tests/conftest.py` stop the run in `pytest_configure` when `TEST_DATABASE_URL`
      is missing or empty, naming the variable and the compose command, and verify by running
      pytest with the variable unset that no test is collected
- [x] 2.2 Add a session fixture that brings the test database to the Alembic head through the
      production migration path, and verify that it works on an empty database and on a
      database that is already migrated
- [x] 2.3 Add a session test engine and truncate the research table before and after every
      test, and verify that a record created by one test is gone in the next one
- [x] 2.4 Add a client fixture that overrides the settings and the session with the test
      database, and verify that `GET /health/ready` answers `200 connected` for it

## 3. Integration matrix

- [x] 3.1 Add `tests/test_research_integration.py` covering create, list with ordering and
      pagination, get, delete, the validation rules, the invalid identifier and the missing
      record, against PostgreSQL
- [x] 3.2 Cover the security matrix on the same client: no key, wrong key, correct key, and
      verify that a rejected request stores and deletes nothing
- [x] 3.3 Add `tests/test_health_integration.py` covering liveness and readiness against the
      test database
- [x] 3.4 Add a test that runs pytest in a subprocess without `TEST_DATABASE_URL` and verifies
      the refusal message

## 4. Documentation

- [x] 4.1 Update the Tests section of `README.md` with the container, `TEST_DATABASE_URL` and
      the run commands, and verify that the commands work as written
- [x] 4.2 Update `AGENTS.md` §8 to state the gate and the commands, and add `TEST_DATABASE_URL`
      to `.env.example` with an empty value and a comment

## 5. Final checks

- [x] 5.1 Run the whole suite against a real PostgreSQL, `uv run ruff check .`,
      `openspec validate feature-007-cross-cutting-test-suite --strict` and
      `openspec validate --specs --strict`, and verify that all four are clean
- [x] 5.2 Record every result in this file and add the container check to
      `docs/manual-testing-backlog.md`, because this machine has no Docker daemon

## Verification

Run on 2026-12-12 on Linux 6.8.0 with uv 0.13.13 and CPython 3.13.18. Docker is not installed
on the machine, so the suite ran against a local PostgreSQL 18.6 cluster on port `5433` with
the same connection string the compose file documents; the container start itself is recorded
in `docs/manual-testing-backlog.md` as `manual-003`.

| Command | Result |
|---|---|
| `uv run pytest` without `TEST_DATABASE_URL` | `ERROR: TEST_DATABASE_URL is not set…`; no test collected (exit 4) |
| `uv run pytest` in a subprocess with a canary `DATABASE_URL` and without `TEST_DATABASE_URL` | the same refusal (exit 4) — a configured database never stands in for the test one |
| `uv run pytest tests/test_health_integration.py` after dropping and recreating the database | `2 passed`; `alembic_version = 20261210_0001` and the `research` table exist afterwards |
| `uv run pytest` against the migrated database | `149 passed, 1 warning`; the warning is the Starlette `httpx2` deprecation |
| `docker compose -f docker/compose.test.yml up -d` (Docker 29.1.3, Compose 2.40.3, Linux Mint 21.3) | `postgres:17-alpine` reports `healthy` on port `5433` |
| `uv run pytest` against the real container | `149 passed` on `postgres:17-alpine` |
| `docker compose -f docker/compose.test.yml down` | container and network removed, port `5433` free |
| `uv run pytest` a second time on the already migrated database | `149 passed` — the upgrade to head is idempotent |
| `uv run ruff check .` | `All checks passed!` |
| `openspec validate feature-007-cross-cutting-test-suite --strict` | `Change 'feature-007-cross-cutting-test-suite' is valid` |
| `openspec validate --specs --strict` | `8 passed, 0 failed` |
| YAML parse of `docker/compose.test.yml` | one `postgres` service, port `5433`, `tmpfs` data directory, `pg_isready` health check |
| Docker Hub tag `postgres:17-alpine` | HTTP `200` |
| truncation between tests | the empty-page test passes after earlier tests created records, so no record leaked |
| `GET /health/ready` on `database_client` | `200 {"status":"ready","database":"connected"}` |
| security matrix | missing and wrong key answer `401` and store or delete nothing; the configured key answers `200` |

The first run on the local cluster also showed that PostgreSQL renders `timestamptz` in the
time zone of the session: a create answered `…Z` while the read answered `…+03:00`. The test
engine now pins `timezone=UTC`, matching Neon and the container, as recorded in `design.md`.
The container image is `postgres:17-alpine` while the first local verification cluster was
PostgreSQL 18.6, so the suite was later run against the real container as well:
`postgres:17-alpine` turned `healthy` on 2026-12-12 and answered the same `149 passed`. `manual-003`
is therefore `Passed`; no check of this change was deferred.

## Workflow follow-up

- Archive the change after the review requirements of `docs/openspec-workflow.md` are
  satisfied; the archive creates `openspec/specs/test-environment/spec.md`.
- Verify the archived result and set the backlog row to `Done`.
