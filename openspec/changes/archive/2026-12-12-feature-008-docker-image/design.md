# Design

## Context

See `proposal.md` — Why. The service is a FastAPI application configured through
`app/core/config.py`, which reads `DATABASE_URL` and `API_KEY` from the environment.
`migrations/env.py` takes the connection string from those same settings, so the migration
path has exactly one URL source. The repository already runs a disposable PostgreSQL for the
suite (`docker/compose.test.yml`); production is the opposite — the service is containerized
and the database stays in Neon. Docker 29.1.3 and Compose 2.40.3 are installed on the
development machine, so the image can be built and exercised for real.

## Goals / Non-Goals

**Goals**

- One image that a plain `docker run` and the compose file both start, with the lockfile as the
  only source of dependency versions.
- No secret, no host state and no development tool inside the image.
- A container that migrates its database, answers `/health/ready` and stops on `SIGTERM`
  without dropping work.

**Non-Goals**

- Publishing to a registry, multi-architecture builds, image signing.
- A second container, a separate migration service or multiple replicas.
- The VPS, the reverse proxy and TLS (`ops-001`).

## Decisions

**Multi-stage build on `python:3.13-slim-bookworm`.**

The builder installs dependencies with a pinned `uv` image
(`ghcr.io/astral-sh/uv:0.13.13`, the version that produced `uv.lock`); the runtime stage
receives the virtual environment and the sources. Debian slim is chosen over Alpine because
`psycopg[binary]` ships glibc wheels: on musl the driver would either be built from source or
need a musl wheel that the pinned version may not provide, adding a build toolchain for no
benefit. *Alternative:* a single-stage build. Rejected — it would put uv, the build cache and
the full source tree of the build into the served image.

**Dependencies are installed before the source is copied.**

`pyproject.toml`, `uv.lock` and `README.md` are copied first and
`uv sync --locked --no-dev --no-install-project` fills the environment; the source is copied
afterwards and the project is installed into the environment. A change to `app/` therefore
reuses the dependency layer, and `--locked` fails the build when `uv.lock` is out of date
instead of resolving versions silently. `--no-dev` keeps pytest, ruff and `fastapi-cli` out of
the image; the server is started through `uvicorn`, which is a runtime dependency.

**The runtime stage contains only what serves.**

`.venv`, `app/`, `alembic.ini`, `migrations/` and the entrypoint. `.dockerignore` keeps
`.env`, the host `.venv`, `.git`, `tests/`, `docs/`, `openspec/`, caches and the compose files
out of the build context — the first is a secret-leak guard, the rest keeps the image small and
the build fast. *Alternative:* copy the whole checkout and delete what is unneeded. Rejected —
a file excluded by `.dockerignore` can never leak, a deleted one was still sent to the daemon.

**A dedicated user `app` (uid 10001) owns the files.**

The image ends with `USER app`; nothing in the application writes to disk, so the code
directory can stay read-only at runtime. *Alternative:* `USER nobody`. Rejected — it has no
home directory and no stable uid, which makes a future volume or cache awkward.

**The entrypoint migrates, then `exec`s the server.**

`docker/entrypoint.sh` runs `alembic upgrade head` and then `exec "$@"`, so the HTTP server
replaces the shell and receives `SIGTERM` directly. A database behind the head is brought
forward before the first request; a database already at head is a no-op. *Alternative:* a
separate one-shot migration service in compose. Rejected for MVP 0.1 — it doubles the compose
surface for a single-instance deployment, and `ops-001` can split it when replicas appear. The
trade-off is explicit: two containers started at the same moment would race on the migration,
which the single-service stack does not do.

**Exec-form `CMD`, `init: true`, 30 seconds to stop.**

The `CMD` is a JSON array, so `uvicorn` is PID 1 and handles `SIGTERM` itself;
`--timeout-graceful-shutdown 30` lets in-flight requests finish. Compose adds `init: true` for
child reaping and `stop_grace_period: 30s`, which is also when Docker would send `SIGKILL`.
*Alternative:* a shell-form `CMD`. Rejected — the shell would be PID 1 and would swallow the
signal.

**Compose passes exactly the settings the service needs and requires the secrets.**

`DATABASE_URL` and `API_KEY` are interpolated as `${DATABASE_URL:?…}` and `${API_KEY:?…}`, so
`docker compose up` fails with a named variable instead of starting a service that cannot
work. `APP_ENV` is `production`, `LOG_LEVEL` defaults to `INFO`. The operator may keep the
values in a `.env` next to the compose file — Compose interpolates it, and it is never part of
the image. *Alternative:* `env_file: .env`. Rejected — it hides which variables the container
actually receives and it does not fail when one is missing.

**The API is published on the loopback interface only.**

`127.0.0.1:8000:8000`. Until `ops-001` puts a TLS-terminating proxy in front of it, nothing
should be reachable from the network, and the port matches the local development address the
README already uses. *Alternative:* `0.0.0.0:8000`. Rejected — it would expose a plain-HTTP API
to the network.

**The health check probes readiness with the standard library.**

The slim image has no `curl`, and adding one for a health check is not worth a package:
`python -c` with `urllib.request` asks `/health/ready`, which is exactly what the container
needs to be useful. *Alternative:* `/health` (liveness). Rejected — it would report healthy
while the database is unreachable.

**The contract is tested statically, not through a Docker daemon.**

`tests/test_container_contract.py` reads the Dockerfile, `.dockerignore` and the compose file
and asserts the invariants that would otherwise regress silently: the locked sync, the final
non-root `USER`, `.env`/`.venv`/`.git` excluded, an exec-form `CMD`, no PostgreSQL service and
no literal secret in the compose file. *Alternative:* build the image inside pytest. Rejected —
the suite must stay runnable without a daemon, and a real build is part of the manual
verification recorded in `tasks.md`.

## Risks / Trade-offs

- [Migrations run in the entrypoint] → two simultaneous starts would race; the compose stack
  runs one service, and `ops-001` revisits this when the deployment grows.
- [The base image is pinned to a tag, not a digest] → `3.13-slim-bookworm` can move within the
  Python 3.13 patch line and Debian's security updates; byte-identical builds would require a
  digest, which freezes those updates. Dependency reproducibility comes from `uv.lock`.
- [A missing `DATABASE_URL` stops the container] → that is the intent; the entrypoint fails
  before the server starts, and compose names the missing variable for the operator.
- [The readiness health check reports unhealthy while Neon is unreachable] → the container is
  still running; `restart: unless-stopped` does not restart a healthy process on a failed
  health check, which is the behavior we want.
- [Static contract tests read files as text] → they assert invariants rather than a build; a
  formatting change can require a test update, which is cheaper than an untested rule.

## Migration Plan

No data or configuration migration. The image is not deployed yet; rollback is a revert of the
commit, and the local workflow (`uv run fastapi dev`) keeps working unchanged.

## Open Questions

None.
