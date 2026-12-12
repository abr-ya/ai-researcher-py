# Proposal

## Why

`docs/MVP_0.1.md` §12 requires the service to run in a reproducible Docker image: pinned
dependencies, a non-privileged user, settings from the environment, no secrets and a clean
shutdown. Acceptance criterion 11 of §16 asks that the image build successfully. Today the
repository contains only the disposable test database (`docker/compose.test.yml`) and no image
of the service, so the service cannot be deployed and that criterion is unchecked.

The image must keep PostgreSQL external: the production database is Neon, and PostgreSQL is
never containerized in production (`AGENTS.md` §11).

## What Changes

- Add `docker/Dockerfile`: a multi-stage build that installs the runtime dependencies from
  `uv.lock` with `uv sync --locked --no-dev`, copies the application and the Alembic
  environment into a slim runtime stage, and runs as a non-privileged user.
- Add `docker/entrypoint.sh`: brings the schema to the Alembic head and then `exec`s the
  server, so the container never answers on a stale schema.
- Add `.dockerignore`: `.env`, the host `.venv`, `.git`, the tests, the docs and the OpenSpec
  workspace never enter the build context.
- Add `docker-compose.yml`: one application service, `DATABASE_URL` and `API_KEY` required
  from the environment, port 8000 published on the loopback interface only, restart on
  failure, a readiness health check and a 30-second stop grace period. No PostgreSQL service.
- Add `tests/test_container_contract.py`: static checks that the image keeps the locked
  install, the non-root user and a secret-free build context, and that the production compose
  stack never starts PostgreSQL.
- Document the build and run commands in `README.md` and `AGENTS.md`, and correct the stale
  "no application code exists yet" bullet in `AGENTS.md` §1.

**Out of scope**: the VPS, the reverse proxy, TLS/HTTPS and the deployment runbook
(`ops-001`); CI (`feature-009`); publishing the image to a registry; multi-architecture
builds; multiple replicas and a separate migration step; changing the API, the schema or the
test environment.

**Affected layers**: `deploy`, `docs`.

## Capabilities

### New Capabilities

- `container-image`: the reproducible service image and the stack that runs it — the locked
  build, the non-privileged user, configuration from the environment only, migrations at
  startup, graceful shutdown, and a compose file that keeps PostgreSQL external.

### Modified Capabilities

None. The API contract, the persisted schema and the test environment do not change.

## Impact

- `docker/Dockerfile`, `docker/entrypoint.sh`, `.dockerignore` (new).
- `docker-compose.yml` (new).
- `tests/test_container_contract.py` (new).
- `README.md` (build and run section), `AGENTS.md` (§1 current state, §8 commands, §11
  deployment).
- No change to `app/`, to the migrations or to the dependencies.
