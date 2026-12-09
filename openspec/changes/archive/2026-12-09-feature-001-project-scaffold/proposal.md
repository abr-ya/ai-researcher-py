# Proposal

## Why

The repository currently holds only documentation, the OpenSpec workspace and the agent
instructions — there is no installable project, no package layout and no pinned toolchain.
Every remaining MVP 0.1 change builds on that base: the application factory (`feature-002`),
the database layer (`feature-003`) and the API endpoints (`feature-004` … `feature-009`)
all assume a uv-managed project that installs from a committed lockfile and an importable
`app/` package. Scaffolding first keeps the later changes about behaviour instead of
about tooling.

## What Changes

- Add `pyproject.toml` describing the project: the pinned Python 3.13 requirement, the
  MVP 0.1 runtime dependencies and the development dependency group.
- Add `uv.lock` and commit it, so that `uv sync` reproduces the same dependency versions
  on every machine and in CI (`docs/MVP_0.1.md` §3, §16.1).
- Add the Ruff configuration — target version, line length and the enabled lint rule set —
  as the single source of style checks for the stage (§3, §14).
- Add `.env.example` listing every setting of the configuration contract with empty values
  and no secrets (§7, §9).
- Create the `app/` package layout from §5 as importable packages: `app/api/v1/`,
  `app/core/`, `app/models/`, `app/schemas/`, `app/repositories/` and `app/services/`.
- Extend `.gitignore` with the artifacts of the new project (virtual environment, caches,
  local environment files).
- Update the "Getting started" section of `README.md` so it describes the real state:
  the project installs, but the application code arrives with `feature-002`.

### Out of scope

This change implements **no runtime behaviour**. Specifically excluded:

- The FastAPI application factory, the `/health` and `/health/ready` endpoints and the
  pydantic-settings configuration object — those are `feature-002`.
- SQLAlchemy models, the session dependency, the database connection and the Alembic
  setup — those are `feature-003`.
- Research schemas, the repository, the service and the CRUD endpoints — `feature-004`.
- The API key dependency — `feature-005`.
- The structured error contract — `feature-006`.
- The test suite and the isolated test database — `feature-007`.
- The Docker image and `docker-compose.yml` — `feature-008`.
- The GitHub Actions workflow — `feature-009`.
- The VPS deployment and its runbook — `ops-001`.

No server can be started and no request can be served after this change; the deliverable is
a correct, reproducible project skeleton.

## Capabilities

### New Capabilities

- `developer-environment`: the reproducible, uv-managed project skeleton — the pinned
  Python toolchain, the committed lockfile, the lint configuration, the importable
  `app/` package layout and the declared environment-variable contract.

### Modified Capabilities

None — no existing capability changes its requirements.

## Impact

- **Affected layer:** `docs` — project skeleton, developer tooling configuration and the
  README's getting-started section. No `api`, `db`, `auth`, `research`, `deploy` or `ci`
  layer is touched.
- **Files added:** `pyproject.toml`, `uv.lock`, `.env.example`, the `app/` package tree.
- **Files changed:** `.gitignore`, `README.md`.
- **Dependencies:** the MVP 0.1 runtime and development dependencies become declared and
  locked, but none of them is imported by application code yet.
- **API, database, deployment:** unchanged. No endpoint, no migration and no container
  exists at the end of this change.
