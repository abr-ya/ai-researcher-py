# Tasks

## 1. Build the image

- [x] 1.1 Add `.dockerignore` excluding `.env`, `.venv`, `.git`, `tests/`, `docs/`,
  `openspec/`, caches and the compose files.
  Verify: the build context contains no `.env` and `docker run --rm --entrypoint ls
  ai-researcher:dev -a /app` lists no `tests`, `docs` or `.env`.
- [x] 1.2 Add `docker/Dockerfile`: builder with pinned `uv`, `uv sync --locked --no-dev`,
  runtime stage on `python:3.13-slim-bookworm`, dedicated user `app` (uid 10001), `USER app`,
  exec-form `CMD`.
  Verify: `docker build -f docker/Dockerfile -t ai-researcher:dev .` succeeds;
  `docker run --rm --entrypoint id ai-researcher:dev` reports `uid=10001(app)`.
- [x] 1.3 Verify the runtime contents: no development tools, application importable.
  Verify: `docker run --rm --entrypoint python ai-researcher:dev -c "import pytest"` fails and
  `-c "import fastapi, app.main"` succeeds.

## 2. Start with a migrated schema

- [x] 2.1 Add `docker/entrypoint.sh` that runs `alembic upgrade head` and then `exec "$@"`.
  Verify: with the test database running, the container reaches `healthy`, and
  `SELECT version_num FROM alembic_version` in that database equals the Alembic head.
- [x] 2.2 Confirm the container is configured only at runtime.
  Verify: started without `DATABASE_URL` it exits non-zero and prints the configuration error;
  started with `DATABASE_URL` and `API_KEY` it answers `/health/ready` with `200` and rejects a
  versioned call without the key with `401`.

## 3. Stop cleanly

- [x] 3.1 Confirm the server receives `SIGTERM` and shuts down within the grace period.
  Verify: `docker stop` returns within a few seconds, the logs show the shutdown sequence and
  the container exit code is `0` (not `137`).

## 4. Run the stack with Compose

- [x] 4.1 Add `docker-compose.yml`: one `api` service built from the Dockerfile,
  `DATABASE_URL` and `API_KEY` required through `${…:?…}`, `APP_ENV=production`,
  `LOG_LEVEL` default, `127.0.0.1:8000:8000`, `restart: unless-stopped`, `init: true`,
  `stop_grace_period: 30s`, readiness health check. No PostgreSQL service.
  Verify: `docker compose config` with the variables set renders one service; `docker compose up
  -d --build` turns the container `healthy`; a create and a list with `X-API-Key` succeed over
  `127.0.0.1:8000`; `docker compose down` removes the container.
- [x] 4.2 Confirm a missing secret fails fast.
  Verify: `env -u DATABASE_URL docker compose config` exits non-zero and names `DATABASE_URL`.

## 5. Tests and documentation

- [x] 5.1 Add `tests/test_container_contract.py`: locked sync, final non-root `USER`, excluded
  `.env`/`.venv`/`.git`, exec-form `CMD`, no PostgreSQL service, no literal secret in the
  compose file.
  Verify: `uv run pytest tests/test_container_contract.py -q` is green.
- [x] 5.2 Document the build and run commands in `README.md`.
  Verify: the commands of the new section build the image and answer a smoke request.
- [x] 5.3 Update `AGENTS.md`: §1 current state, §8 docker commands, §11 what the container now
  provides and what `ops-001` still owns.
  Verify: the statements match the files and the commands that were run.
- [x] 5.4 Final gate: `uv run ruff check .`, the full suite against the test database, and
  `openspec validate feature-008-docker-image --strict`.

## Verification

| Check | Result |
|---|---|
| `docker build -f docker/Dockerfile -t ai-researcher:dev .` | built from `uv.lock`; image 70.8 MB |
| container identity and contents | `uid=10001(app)`; `/app` holds only `.venv`, `app`, `alembic.ini`, `migrations`; no `.env`, no `tests`; `import pytest` fails, `import fastapi, app.main` succeeds |
| migrations applied on start | `alembic_version = 20261210_0001` in the test database; `/health/ready` answered `200 connected` |
| container started without `DATABASE_URL` | exits with `DATABASE_URL is not set: the container has no database to migrate` before the server starts |
| versioned call without the key | `401`; a create and a list with the key answered `201` and `200` |
| graceful stop on `SIGTERM` | `docker stop` returned in 545 ms, exit code `0`, logs show `Shutting down` / `Application shutdown complete` |
| `docker compose config` | one service, `api`; without `DATABASE_URL` (and with the local `.env` excluded through `--env-file /dev/null`) it exits `1` and names the variable |
| `docker compose up -d --build` → healthy → smoke requests → `down` | container `healthy`, `/health/ready` `200`, create `201`, list `200`; `down` removed the container and the network and freed port 8000 |
| `uv run pytest` (full suite) | `159 passed, 1 warning` (the Starlette `httpx2` deprecation) |
| `uv run ruff check .` | `All checks passed!` |
| `openspec validate feature-008-docker-image --strict` | valid |
