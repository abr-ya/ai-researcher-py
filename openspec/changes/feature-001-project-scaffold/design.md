# Design

## Context

See `proposal.md` for the motivation and `specs/developer-environment/spec.md` for the
requirements. What shapes the approach here:

- The repository has no code and no dependency files; every artifact of this change is
  created from scratch.
- The stage pins its toolchain (`docs/MVP_0.1.md` §3): Python 3.13, uv, and dependency
  versions locked in `uv.lock`.
- `AGENTS.md` §2 forbids relying on the system interpreter — on the development machine
  the system Python is 3.10, older than the pinned version.
- The application layout is fixed by `docs/MVP_0.1.md` §5, and the layering rules of
  `AGENTS.md` §3 decide which module belongs to which later change.

## Goals / Non-Goals

**Goals:**

- One command installs the project with the pinned interpreter and the exact locked
  dependency versions, on Linux and on Windows 11.
- The `app/` layer packages exist and are importable, so later features add modules
  instead of restructuring the tree.
- Every runtime setting of `docs/MVP_0.1.md` §9 is declared in `.env.example` with no
  real value, and real environment files stay untracked.
- One Ruff configuration that local development and CI both use.

**Non-Goals:**

- No runtime behaviour, no server, no database access, no endpoint.
- No test suite — `feature-007` owns it; this change writes no test file.
- No `alembic.ini`, no `migrations/`, no `docker/`, no `docker-compose.yml`, no
  `.github/workflows/` — those belong to `feature-003`, `feature-008` and `feature-009`.

## Decisions

**uv as the only toolchain, with the interpreter pinned to 3.13.**
`pyproject.toml` declares `requires-python = ">=3.13,<3.14"`, and a committed
`.python-version` file pins the interpreter uv provisions and uses.
*Alternative:* rely on the system interpreter with `pip`. Rejected — the system Python on
the machine is 3.10, and `AGENTS.md` §2 explicitly forbids depending on it.

**Version pinning lives in the lockfile, not in `pyproject.toml`.**
`pyproject.toml` declares lower bounds (compatible releases) for each dependency;
`uv.lock` pins the exact resolved version of the whole graph and is committed.
*Alternative:* `==` pins in `pyproject.toml`. Rejected — it duplicates the lockfile and
makes every dependency update a two-place edit.

**The whole MVP 0.1 dependency set is declared now, in one change.**
Runtime: `fastapi`, `uvicorn[standard]`, `pydantic`, `pydantic-settings`, `sqlalchemy`,
`psycopg[binary]`, `alembic`. Development group: `pytest`, `httpx`, `ruff`.
*Rationale:* `uv.lock` then stays frozen for the whole stage — CI installs one artifact
and no feature changes the lockfile. *Alternative:* add each dependency in the feature
that imports it. Rejected — it would make almost every later change touch `uv.lock`,
which is exactly the churn the stage should not have. No module imports these packages
yet; the set is the list from `docs/MVP_0.1.md` §3.

**The project is an installable package built with hatchling.**
`[build-system]` uses `hatchling` and the wheel target packages `app`, so `uv sync`
installs the project in editable mode and `import app` works from any working directory.
*Alternative:* a virtual project (no build backend) plus `pythonpath` in the pytest
configuration. Rejected — it would break imports when the server is started from another
directory, and it hides packaging errors until deployment.

**Only package directories are created; no stub modules.**
`app/` and its layer packages (`app/api/v1/`, `app/core/`, `app/models/`, `app/schemas/`,
`app/repositories/`, `app/services/`) get `__init__.py` files and nothing else. Every
module arrives with the change that implements it: `app/main.py` and `app/core/config.py`
with `feature-002`, `app/core/database.py` and `app/models/research.py` with `feature-003`,
the schemas, repository, service and `app/api/v1/research.py` with `feature-004`.
*Alternative:* create every module from §5 as an empty placeholder. Rejected — empty
modules are dead code and the placeholder for a module nobody needs yet is speculation.

**Ruff configuration lives in `pyproject.toml`.**
`[tool.ruff]` sets `target-version = "py313"`, `line-length = 100` and the rule set
`["E", "F", "I", "UP", "B"]`; `per-file-ignores` silences the unused-import rule in
`__init__.py` files. `I` (import sorting) and `UP` (pyupgrade) are included because the
project is greenfield — there is no legacy to preserve. *Alternative:* a separate
`ruff.toml`. Rejected — a second configuration file is a second source of truth for the
same tool.

**`.env.example` mirrors the configuration contract exactly.**
It lists `APP_ENV`, `APP_NAME`, `API_V1_PREFIX`, `DATABASE_URL`, `API_KEY` and
`LOG_LEVEL`, each with an empty value; `DATABASE_URL` and `API_KEY` stay empty rather
than carrying a placeholder that looks like a credential. The settings object that reads
them is implemented by `feature-002`.

## Risks / Trade-offs

- **[Risk] The install needs network access to fetch the pinned interpreter and the
  wheels.** → Mitigation: the README states the install command and the standalone
  interpreter command; CI provisions the interpreter through the uv setup action.
- **[Risk] Declaring dependencies before they are used can leave an unused dependency
  behind.** → Mitigation: the set is exactly the `docs/MVP_0.1.md` §3 list, and each
  dependency is imported by the feature that needs it within this stage.
- **[Risk] Windows 11 support is not exercised on the development machine, which runs
  Linux.** → Mitigation: the lockfile is resolved for all platforms, and the CI matrix
  of `feature-009` runs the lint and install steps on Windows as well.
- **[Trade-off] A single large dependency declaration makes the first change bigger than
  the code it produces.** → Accepted: the alternative is lockfile churn in almost every
  later change, which is worse.

## Migration Plan

Not applicable. The change adds no runtime behaviour, no schema, no migration and no
deployment artifact; it cannot break a running instance. Rollback is a revert of the
commit.

## Open Questions

None that affect this change. The related question of which database the test suite runs
against is settled by the project owner: the tests run against a separate local
PostgreSQL container, never against the production Neon database. The rules that follow
from that decision — the test database lives in `docker/compose.test.yml`, its connection
string comes from `TEST_DATABASE_URL` and the suite refuses to start without it, the
schema is built by the Alembic migrations, and the tables are truncated between tests —
are written into the `feature-003` and `feature-007` specifications, not here. The project
documents that describe the test database (`docs/MVP_0.1.md` §11 and §12, `AGENTS.md` §8,
`openspec/config.yaml`) state the same decision.
