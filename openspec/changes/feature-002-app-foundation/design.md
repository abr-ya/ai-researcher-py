# Design

## Context

The repository has a toolchain, a lockfile and an empty `app/` package. `feature-001`
deliberately created no stub modules: every module arrives with the change that implements
it. This change is the first one that implements application code, so it decides how the
application is assembled and how it is configured.

Three things are already fixed and shape the approach:

- `docs/MVP_0.1.md` §5 fixes the directory layout, and it lists `app/api/v1/health.py` —
  the health module belongs under `api/v1/` even though its endpoints are served at the
  root.
- `docs/MVP_0.1.md` §7.1 fixes the health contracts: `GET /health` answers
  `{"status": "ok"}`, `GET /health/ready` answers `{"status": "ready",
  "database": "connected"}` and answers `503` when the database cannot be reached.
- `DATABASE_URL` is a SQLAlchemy dialect URL (`postgresql+psycopg://…?sslmode=require`),
  because the whole stage talks to PostgreSQL through SQLAlchemy 2.x with psycopg 3.

The stage has no database yet: `feature-003` brings the models, the session dependency and
Alembic, and Neon credentials do not exist on this machine. The readiness endpoint
therefore has to be written against a database that is usually absent.

## Goals / Non-Goals

**Goals:**

- One place that knows how to build the application, so `uvicorn` and `fastapi dev` load the
  same object.
- One settings object that every module reads, with secrets masked when printed.
- Health endpoints that answer truthfully when the database is missing, unreachable or
  working — including the case where no database is configured at all.
- Tests that never touch the production database and never need one.

**Non-Goals:**

- The `/api/v1` research endpoints, the schemas, the repository and the service — they
  arrive with `feature-004`.
- The session dependency, the models and the Alembic setup — they arrive with
  `feature-003`.
- The API key check — it arrives with `feature-005`.
- The structured error body — it arrives with `feature-006`. The body of a `503` from the
  readiness endpoint therefore follows the health shape of §7.1 and is explicitly marked as
  provisional.
- The `/api/v1` router. Nothing is mounted under the versioned prefix yet, so
  `API_V1_PREFIX` is declared and consumed only from `feature-004` on. There is no empty
  aggregate router to create in this change.

## Decisions

**The application is built by a factory and exposed as a module-level object.**

`app/main.py` provides `create_app()` returning a configured `FastAPI` instance, and a
module-level `app = create_app()` so that `uvicorn app.main:app` and `fastapi dev` load
the same application.
*Alternative:* build the `FastAPI` object only at module level. Rejected — a factory is
what lets the tests build an application with overridden settings without patching the
module.

**Settings are a single pydantic-settings object, read through one cached accessor.**

`app/core/config.py` defines a `Settings` class over the six declared variables
(`APP_ENV`, `APP_NAME`, `API_V1_PREFIX`, `DATABASE_URL`, `API_KEY`, `LOG_LEVEL`) and a
`get_settings()` accessor cached with `lru_cache`. The settings object is injected into
the health routes as a FastAPI dependency, so a test can replace it.
*Alternative:* read `os.environ` directly in every module. Rejected — it spreads the
knowledge of where a value comes from across the codebase and makes the tests depend on
the process environment.
*Alternative:* `Settings` at module import time. Rejected — the values would be frozen at
import, before a test could override them.

**Every setting has a default, so the application always starts.**

`DATABASE_URL` and `API_KEY` default to an empty value; the other four default to the
values of `.env.example`. The application therefore starts on a fresh checkout with no
environment file, and the readiness endpoint reports the missing database instead of the
application failing to boot.
*Alternative:* make `DATABASE_URL` required. Rejected for this stage — it would make
`uv run fastapi dev` fail on a machine that has no Neon credentials yet, and the health
endpoints are exactly the thing that must stay answerable in that situation. The
requirement that the key protects the endpoints arrives with `feature-005`.

**The database URL and the API key are secret values.**

Both are typed as `SecretStr`, so a printed settings object shows `**********` instead of
the value, and the value is read explicitly with `get_secret_value()`.
*Alternative:* plain `str` fields plus a convention about not logging them. Rejected — the
guarantee should hold by construction, not by care.

**The health module lives under `api/v1/`, and its router is mounted at the root.**

`app/api/v1/health.py` holds an `APIRouter` with the two routes; `app/main.py` mounts it
without a prefix, so the endpoints answer at `/health` and `/health/ready`.
*Alternative:* `app/api/health.py` outside the versioned directory. Rejected —
`docs/MVP_0.1.md` §5 lists the module under `api/v1/`, and the versioned directory is where
the endpoint modules of the application belong. The mount point is the root because the
health endpoints are not part of the versioned API.
*Alternative:* mount the health router under `API_V1_PREFIX`. Rejected — the endpoints
would answer at `/api/v1/health`, which contradicts §7.1 and the open question about their
placement.

**The readiness probe goes through SQLAlchemy, in `core/database.py`.**

`app/core/database.py` exposes
`check_database(database_url: str, timeout: float = PROBE_TIMEOUT_SECONDS) -> bool`. It
builds a one-shot engine — `create_engine(url, poolclass=NullPool, connect_args={
"connect_timeout": N})` — opens a connection, runs `SELECT 1` and reports whether it worked.
`NullPool` means no connection is kept between probes and no pool outlives the call.
*Alternative:* a direct `psycopg.connect()` probe. Rejected — the value of
`DATABASE_URL` is a SQLAlchemy dialect URL (`postgresql+psycopg://`), which `psycopg`
cannot parse on its own; converting it back to a libpq DSN would mean a second parser and
a second place that knows the shape of the connection string. The engine is needed by
`feature-003` in any case, and one place that knows the URL is better than two.
*Alternative:* the ORM models and the session. Rejected — they arrive with `feature-003`,
and the probe must not depend on a table existing.
*Alternative:* a shared, long-lived engine created at startup. Rejected — the readiness
route takes the URL from its injected settings, and a module-level engine would be built
from the process environment instead of from the injected value, which would make the
tests depend on the real database.

**The probe has a deadline over the whole attempt, and a missing URL is not an error.**

The driver bounds the connection phase on its own, but only that phase. psycopg makes one
attempt per resolved address of the host — the pooled host of the provider publishes IPv4 and
IPv6 addresses alike — and every attempt gets `connect_timeout` seconds. Nothing bounds the
authentication that follows, and nothing bounds the query: a database that accepts the
connection and never answers the query holds the request open for as long as the database
takes to answer. That is what happened against the provider database, where the query waited
at the pooler for a compute that was waking up.

The deadline over the whole attempt is therefore enforced by the application: the attempt runs
in a worker thread, and the probe stops waiting when the deadline passes and reports the
database as unreachable. An empty `DATABASE_URL` is reported as "not configured" without
a connection attempt at all.
*Alternative:* rely on `connect_timeout` alone. Rejected — it bounds the connection phase only,
so the promise that a hanging database cannot hold the readiness request open does not hold.
*Alternative:* a server-side `statement_timeout`. Rejected — the timer starts when the query
reaches the server, and a query that waits at the pooler for a compute that is waking up never
reaches it.
*Alternative:* no bound at all, and let the caller time out. Rejected — an unbounded probe
turns a database problem into a hanging health check.

**The connection string is brought to the driver of the project.**
The provider of the database hands out its connection string in the plain PostgreSQL form
(`postgresql://…`), while the project talks to PostgreSQL through SQLAlchemy 2.x with
psycopg 3, so the URL has to name that driver (`postgresql+psycopg://…`). The settings
object rewrites the plain form once, where the configuration contract lives.
*Alternative:* require the driver in the URL and let the developer write it. Rejected — the
plain form is the one the provider hands out, and a URL that names an unavailable driver
fails with an error about a missing plugin rather than about the format.
*Alternative:* normalize in the probe and again in the session layer. Rejected — two places
that know the shape of the URL.

**The health responses are Pydantic models in `app/schemas/health.py`.**

Two models, `HealthStatus` and `ReadinessStatus`, live in the schemas module and are
used as `response_model`, so the OpenAPI document describes the bodies exactly.
*Alternative:* return plain dictionaries. Rejected — the wire format belongs to the
schemas layer.

**The `503` body of the readiness endpoint follows the health shape.**

It answers `{"status": "not_ready", "database": "not_configured"}` when no database is
configured and `{"status": "not_ready", "database": "unavailable"}` when the configured
database cannot be reached.
*Alternative:* the structured error body of `feature-006`. Rejected for now — that shape is
not published yet, and this change must not invent it. The body is provisional and
`feature-006` may restate it.

**The development server keeps using `fastapi dev`, so `fastapi-cli` is added to the
development group.**

`fastapi dev` needs the `fastapi-cli` package; the runtime extra `fastapi[standard]` would
also pull it, together with OpenTelemetry, Jinja and email validation that this service has
no use for. Adding `fastapi-cli` alone keeps the dependency set to what the documented
command needs.
*Alternative:* `uvicorn app.main:app --reload`. Rejected — `AGENTS.md` §8 and
`docs/MVP_0.1.md` §12 both name `uv run fastapi dev` as the way to start the service, and
changing that wording in two documents to avoid one development dependency is the more
expensive option.

**The first tests cover the health endpoints and never reach a database.**

`tests/test_health.py` drives the application through `TestClient`. The liveness route is
tested against the real implementation. The readiness route is tested with the settings
dependency overridden: one case replaces the database check with a stub that succeeds, one
points the URL at a closed local port to exercise the real failure path, and one uses an
empty URL for the "not configured" path. The stubbing replaces one function, not the
route, so the status codes and bodies are still produced by the endpoint itself.
*Alternative:* only test the liveness route and defer the readiness route. Rejected — the
readiness route is the one with a failure mode, and it is testable without a database.

## Risks / Trade-offs

- **`fastapi-cli` changes `uv.lock` once.** The `feature-001` design wanted the lockfile
  frozen for the whole stage, so that CI installs one artifact. This is the one exception,
  and it buys the documented `uv run fastapi dev` command. Every later change keeps the
  lockfile untouched.
- **The `503` body may change.** `feature-006` publishes the error contract; the health
  body written here is provisional and will be restated there if the two disagree.
- **A probe that does not answer leaves a worker behind.** The worker is abandoned when the
  deadline passes and ends when the database finally answers. Repeated probes against a
  database that never answers leave one worker per probe, and the service reports the
  database as unreachable while they pile up.
- **The readiness route is untested against a real PostgreSQL.** The "database connected"
  path is verified by a stub in the test suite, because the test suite must not reach the
  provider database. The check against the provider database is recorded in the manual
  testing backlog and runs for real with this change.
- **The engine lives in `core/database.py` before the models do.** `feature-003` grows that
  module with the session dependency and the models instead of creating it. The backlog row
  for `feature-003` is adjusted accordingly.
