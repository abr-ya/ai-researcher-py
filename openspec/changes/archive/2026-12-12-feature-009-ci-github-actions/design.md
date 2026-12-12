# Design

## Context

See `proposal.md` — Why. `docs/MVP_0.1.md` §14 lists the five steps the pipeline must run.
Since `feature-007` the suite is strict: `tests/conftest.py` stops the run in
`pytest_configure` unless `TEST_DATABASE_URL` is set, it builds the schema through the
production Alembic migrations and it truncates the research table between tests. The
development database is Neon, so a pipeline that reuses `DATABASE_URL` would both test the
wrong thing and touch production data.

The repository already verifies invariants of files it cannot execute (`tests/
test_container_contract.py` reads the Dockerfile and the compose file). A workflow has the
same property: only GitHub can run it, so the parts that can be checked from the repository
are checked from the repository.

## Goals / Non-Goals

**Goals**

- One job that reproduces the local definition of done: locked install, Ruff, the full suite.
- A test database owned by the run, with the same image as the local container.
- A pipeline that keeps working for contributors who have no access to the repository
  secrets.

**Non-Goals**

- Deployment, image publishing, coverage, a version matrix, caching beyond uv's default.
- Branch protection and required checks — those are GitHub settings, not files.

## Decisions

**Triggers: a push to `master` and a pull request against `master`.**

A pull request already runs the workflow for its head commit, so adding a push trigger for
every branch would run each commit twice and spend minutes for nothing. The exception is a
direct push to `master`, which has no pull request and must still be checked. *Alternative:*
run on every push. Rejected — duplicate runs and a noisy checks list.

**One job, `ubuntu-24.04`.**

The steps share the virtual environment and the database, and none of them is slow enough to
justify parallelism. The runner is pinned to `24.04` rather than `latest`, because the
`latest` label moved to `26.04` in 2026 and a moving base image changes the environment under
a green build. *Alternative:* a matrix of operating systems. Rejected for MVP 0.1 — the
service runs on Linux in production, and the repository has no OS-specific code.

**uv installs Python as well.**

`astral-sh/setup-uv` provides uv and sets `UV_PYTHON` to 3.13, so `uv sync --locked` brings the
interpreter from the lockfile constraints without `actions/setup-python` in front of it.
`enable-cache: true` caches the uv cache directory, keyed on `uv.lock` and `pyproject.toml`,
which is the same input that decides the dependencies. *Alternative:* `actions/setup-python` +
`pip install uv`. Rejected — two tools for one job, and the cache key would be less precise.

**The test database is a service container with the image of the local suite.**

`postgres:17-alpine` — the same tag as `docker/compose.test.yml` — publishes `5433:5432`, so
`TEST_DATABASE_URL` is the very string a developer exports locally. The service declares a
`pg_isready` health check; GitHub waits for it before the steps run, so the suite never starts
against a database that is still initializing. *Alternative:* `postgres:latest`. Rejected —
the local suite and CI would test different majors. *Alternative:* a Neon branch per run.
Rejected — it needs a secret, it is slower, and the suite is specified against a disposable
local database.

**No secret is wired into the pipeline.**

The workflow defines no `env` from `secrets` and no `DATABASE_URL`, so a fork pull request and
a first-time contributor get the same result as the maintainer. `permissions: contents: read`
narrows the token in case a step is ever added that would otherwise inherit write access.
*Alternative:* pass the Neon URL to a separate integration job. Rejected — it would test
production's data with production credentials on every push.

**A new push supersedes the previous run of the same ref.**

`concurrency: ci-${{ github.ref }}` with `cancel-in-progress: true` stops a superseded run, so
a branch that receives three pushes does not leave two stale runs burning minutes. *Alternative:*
let every run finish. Rejected — the last commit is the one that matters, and the earlier
results are already obsolete.

**The workflow contract is a test, not a comment.**

`tests/test_ci_workflow.py` parses `.github/workflows/ci.yml` with PyYAML and asserts: the two
triggers, `uv sync --locked`, a Ruff step, a pytest step carrying `TEST_DATABASE_URL`, the
`postgres:17-alpine` service with a health check and the matching port mapping,
`permissions: contents: read`, and the absence of `secrets.` anywhere in the file. A change
that drops the database from CI, or starts relying on a secret, fails locally before it fails
on GitHub. `pyyaml` moves into the development dependency group so the test imports a declared
dependency instead of a transitive one. *Alternative:* trust the YAML and check it only by
pushing. Rejected — the same reasoning as the container contract, and a broken pipeline is
exactly the moment when CI cannot report it.

**The pipeline does not deploy.**

`ops-001` owns deployment, and an automatic deploy from a branch is a risk the solo project
does not need at MVP 0.1. §14 calls automated deployment optional. *Alternative:* deploy on
`master`. Rejected for now; it can become its own change when the VPS is stable.

## Risks / Trade-offs

- [The first real run cannot be verified locally] → the workflow contract test covers the
  parts that can be checked from the repository, and the first push is recorded as a manual
  check in `docs/manual-testing-backlog.md`.
- [A GitHub change to an action's major tag can break the pipeline] → each action is pinned to
  an exact release tag (`actions/checkout@v7.0.1`, `astral-sh/setup-uv@v10.4.2`), so the
  version only moves when the repository moves it.
- [The service container costs startup time] → `pg_isready` waits in seconds, and the whole
  job stays far below the runner limit; the job also declares a timeout so a hung step cannot
  occupy a runner for an hour.
- [Fork pull requests run code from the fork] → the token is read-only and no secret is
  exposed, which is the standard posture for a public repository; the test database is
  disposable and isolated per run.

## Migration Plan

No data migration. Once the workflow is merged, the first push to `master` starts it; if it
fails, the checks can be run locally with the same commands, which the README lists side by
side. Rollback is a revert of the commit.

## Open Questions

None.
