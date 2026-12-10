# Proposal

## Why

The repository has a toolchain and an application package, but nothing that starts: there
is no app factory, no settings module and no endpoint a client can call. Every later
change of MVP 0.1 — the Research CRUD, the API key, the database layer — builds on a
running FastAPI application with a declared configuration contract, so that foundation has
to exist before them. This change is also where the two open questions about the health
endpoints are settled in a published spec rather than in code.

## What Changes

- Add `app/main.py` — the FastAPI app factory that builds the application, mounts the
  health router and exposes the ASGI application object.
- Add `app/core/config.py` — a pydantic-settings `Settings` class that loads the declared
  environment variables (`APP_ENV`, `APP_NAME`, `API_V1_PREFIX`, `DATABASE_URL`, `API_KEY`,
  `LOG_LEVEL`) from the environment and from a local `.env` file, with documented defaults
  and no real secret value in the repository.
- Add `app/api/v1/health.py` — the liveness endpoint `GET /health` and the readiness
  endpoint `GET /health/ready`. Both live at the root of the application, outside the
  versioned `/api/v1` prefix, which settles the open question about their placement.
- The readiness endpoint probes the configured database with a short-timeout connection
  and answers `503` when the database is unreachable or not configured. It never reports
  readiness without a working connection.
- Add `app/core/database.py` — the reachability probe used by the readiness endpoint.
  The module comes with the probe and grows into the engine, the session dependency and
  the models in `feature-003`.
- Add `fastapi-cli` to the development dependency group, so that the documented
  `uv run fastapi dev` command works.
- Add the first tests of the project — the settings, the application factory, the probe
  and the health endpoints. No test connects to the production database.

**Out of scope** for this change: the Research CRUD and the `/api/v1` router
(`feature-004`), the SQLAlchemy session layer and the Alembic setup (`feature-003`), the
API key check (`feature-005`), the structured error body (`feature-006`), the Docker image
(`feature-008`) and CI (`feature-009`). The API key is not required by the application yet,
and no versioned endpoint is mounted yet, so the configuration contract of both is
published as-is and tightened by the change that starts using them.

**Affected layers**: `api`, `db`, `docs`.

## Capabilities

### New Capabilities

- `application-configuration`: the runtime settings contract of the service — which
  environment variables are read, which of them have defaults, and that a secret reaches
  the process only through the environment.
- `service-health`: the liveness and readiness behavior of the running service — where the
  endpoints live, what they answer, and how readiness reacts to an unreachable database.

### Modified Capabilities

None. The `developer-environment` capability already requires the example environment file
to list the whole configuration contract, and this change does not add a setting to it.

## Impact

- New modules: `app/main.py`, `app/core/config.py`, `app/core/database.py`,
  `app/api/v1/health.py`, `app/schemas/health.py` and the test modules of this change.
- New dependency: `fastapi-cli` in the development group; `uv.lock` changes once, for the
  first time since `feature-001`.
- The application becomes startable: `uv run fastapi dev` serves the health endpoints and
  Swagger UI.
- `README.md` and `AGENTS.md` gain the commands that now work, and the statement about the
  test database is corrected to describe the stage the test-database gate arrives in.
- No existing endpoint, response shape or status code changes.
