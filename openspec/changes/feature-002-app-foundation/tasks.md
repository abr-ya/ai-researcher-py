# Tasks

## 1. Database reachability probe

- [x] 1.1 Add `app/core/database.py` with a `check_database(database_url)` function that
      reports an unconfigured database as unreachable without a connection attempt, and
      that otherwise opens a connection with a bounded timeout and runs `SELECT 1`, and
      verify with `uv run python -c "from app.core.database import check_database;
      print(check_database(''))"` that an empty URL answers `False`
- [x] 1.2 Add `tests/test_database.py` covering the unconfigured case and the unreachable
      case, and verify that `uv run pytest tests/test_database.py` passes and that no test
      opens a connection to a configured database

## 2. Configuration

- [x] 2.1 Add `app/core/config.py` with a `Settings` class over `APP_ENV`, `APP_NAME`,
      `API_V1_PREFIX`, `DATABASE_URL`, `API_KEY` and `LOG_LEVEL`, a `get_settings()`
      accessor and the documented defaults, and verify that `uv run python -c "from
      app.core.config import get_settings; print(get_settings().app_name)"` prints the
      default application name on a checkout without a `.env` file
- [x] 2.2 Read the settings from the environment and from a local `.env` file, keep
      `DATABASE_URL` and `API_KEY` as secret values, and verify that a printed settings
      object shows both as masked and that a value present in the environment is used
- [x] 2.3 Add `tests/test_config.py` covering the defaults, the environment override, the
      `.env` file and the masking of the secret values, and verify that
      `uv run pytest tests/test_config.py` passes
- [x] 2.4 Bring a database connection string that names the plain PostgreSQL scheme to the
      driver of the project, and verify that `uv run pytest tests/test_config.py` passes
      and that the URL the provider hands out names the driver the project talks through
- [x] 2.5 Cover the rewritten and the untouched URL in `tests/test_config.py`, and verify
      that `uv run pytest` stays green

## 3. Application factory and health endpoints

- [x] 3.1 Add `app/schemas/health.py` with the response models of the liveness and the
      readiness endpoint, and verify that they import and that the OpenAPI document lists
      both schemas
- [x] 3.2 Add `app/api/v1/health.py` with the liveness endpoint at `/health` and the
      readiness endpoint at `/health/ready`, mount its router at the root of the
      application, and verify that `curl -s http://127.0.0.1:8000/health` answers
      `{"status":"ok"}` and that `curl -s -o /dev/null -w '%{http_code}'
      http://127.0.0.1:8000/api/v1/health` answers `404`
- [x] 3.3 Make the readiness endpoint answer `200` with the connected status when the
      probe succeeds and `503` without reporting readiness when the database is
      unreachable or not configured, and verify the `503` answer with
      `curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8000/health/ready` on a
      checkout without a configured database
- [x] 3.4 Add `tests/test_health.py` covering the liveness answer, the readiness answer
      with a successful probe, the readiness answer with an unreachable database and the
      readiness answer without a configured database, and verify that
      `uv run pytest tests/test_health.py` passes and that no test reaches the production
      database
- [x] 3.5 Add `app/main.py` with a `create_app()` factory that builds the FastAPI
      application with the title and the version from the settings, applies the log level,
      and exposes the module-level `app` object, and verify that
      `uv run python -c "from app.main import app; print(app.title)"` prints the
      application name
- [x] 3.6 Add `tests/test_app.py` verifying that the factory returns an application, that
      the OpenAPI document is generated and that the log level is applied, and verify that
      `uv run pytest tests/test_app.py` passes
- [x] 3.7 Add the pytest configuration to `pyproject.toml` and verify that
      `uv run pytest` collects the tests of the `tests/` directory

## 4. Development server dependency

- [x] 4.1 Add `fastapi-cli` to the development dependency group in `pyproject.toml` and
      verify that `uv sync` resolves it and that `uv run fastapi --version` prints the
      version instead of the "install fastapi[standard]" hint
- [x] 4.2 Commit the regenerated `uv.lock` with the change and verify that
      `uv sync --frozen` installs exactly the locked set and that `uv run ruff check .`
      still passes

## 5. Documentation

- [x] 5.1 Update `README.md` with the commands that work now — starting the service with
      `uv run fastapi dev`, calling the two health endpoints and reading the Swagger UI —
      and verify that every command in the updated section runs as written
- [x] 5.2 Update `AGENTS.md` §8 with the working development commands and correct the
      statement about the test database to describe the stage the test database gate
      arrives in, and verify that the documented commands match the ones in `README.md`
- [x] 5.3 Add `docs/manual-testing-backlog.md` with the readiness check against a real
      PostgreSQL, and verify that the entry names the environment it needs and the command
      that performs the check

## 6. Provider database

- [x] 6.1 Wire the connection string of the provider into the local environment file and
      verify that the settings read it, that it names the driver of the project and that
      it carries `sslmode=require`
- [x] 6.2 Start the service against that database and verify that `GET /health/ready`
      answers HTTP 200 with `{"status":"ready","database":"connected"}`
- [x] 6.3 Record the result of the check in `docs/manual-testing-backlog.md` and verify
      that no check of this change stays deferred

## 7. Final checks

- [x] 7.1 Run `uv run ruff check .` and `uv run pytest` over the whole suite and verify
      that both are clean
- [x] 7.2 Run `openspec validate feature-002-app-foundation --strict` and verify that it
      reports no problem
- [x] 7.3 Record the result of every check above in this file, together with the checks
      that were deferred to the manual testing backlog, and verify that no deferred check
      is missing from `docs/manual-testing-backlog.md`

## Verification

Run on 2026-12-10 on Windows 11 with uv 0.13.12 and CPython 3.13.18, against the Neon
database named by the local `.env`. The connection string was never printed; only its
shape was read back from the settings.

| Command | Result |
|---|---|
| `uv sync` | 46 packages resolved, environment created from `uv.lock` |
| `uv run python -c "..."` reading `get_settings().database_url` | scheme `postgresql+psycopg`, `sslmode=require`, user, password and database present, host masked |
| `uv run ruff check .` | `All checks passed!` |
| `uv run pytest` | `26 passed, 1 warning` — the warning is the Starlette `httpx2` deprecation, not a failure |
| `openspec validate feature-002-app-foundation --strict` | `Change 'feature-002-app-foundation' is valid` |
| `uvicorn app.main:app --port 8022` + `curl -s http://127.0.0.1:8022/health` | `{"status":"ok"}` — HTTP 200 |
| `curl -s http://127.0.0.1:8022/health/ready` | `{"status":"ready","database":"connected"}` — HTTP 200 in 2.6 s, after the database woke up |
| The same readiness route with an empty `DATABASE_URL` | `503` with `{"status":"not_ready","database":"not_configured"}` |

`manual-001` in `docs/manual-testing-backlog.md` is closed by the run above and marked
`Passed`; no check of this change stays deferred.

## Workflow follow-up

- Archive the change after the review requirements of `docs/openspec-workflow.md` are
  satisfied.
- Verify the archived result and set the backlog row to `Done`.
