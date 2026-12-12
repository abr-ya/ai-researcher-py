# Proposal

## Why

`docs/MVP_0.1.md` §14 requires GitHub Actions on push and pull request: install Python,
install uv, install the dependencies from the lockfile, run the code checks with Ruff and run
`pytest`. The repository has no `.github/` directory, so every check is manual: a broken
import, a lint error or a failing test is discovered only when a developer runs the commands,
and a pull request can be merged without any of them having passed. `AGENTS.md` §1 already
names `feature-009` as the missing piece of MVP 0.1, next to the VPS deployment.

The pipeline also has to respect the rule the suite gained in `feature-007`: a test run
without `TEST_DATABASE_URL` must not start, and it must never fall back to a production
connection string. CI therefore needs its own disposable PostgreSQL, not a secret that points
at Neon.

## What Changes

- Add `.github/workflows/ci.yml`: one job on `ubuntu-24.04` that checks out the repository,
  installs uv with a pinned Python 3.13, runs `uv sync --locked`, `uv run ruff check .` and
  `uv run pytest` against a `postgres:17-alpine` service container.
- Start the run on a push to `master` and on a pull request that targets `master`, with a
  concurrency group so a new push supersedes the previous run of the same ref.
- Keep the token read-only (`permissions: contents: read`) and keep the pipeline secret-free:
  the database is the service container, and no repository secret is needed.
- Add `tests/test_ci_workflow.py`: static checks of the workflow contract — the triggers, the
  locked install, the lint and test steps, the PostgreSQL service and the absence of any
  secret-dependent step.
- Document the pipeline in `README.md` and `AGENTS.md`, and note the first real run as a
  manual check, because a workflow can only be executed by GitHub.

**Out of scope**: deploying from CI (the deployment stays manual in `ops-001`), building or
pushing the service image, coverage measurement and thresholds, a matrix of Python versions
or operating systems, dependency review, Dependabot and branch protection settings (they live
in the GitHub UI, not in the repository).

**Affected layers**: `ci`, `docs`.

## Capabilities

### New Capabilities

- `continuous-integration`: the pipeline that checks a change — when it runs, that it installs
  from the lockfile, that it lints, that it runs the suite against its own disposable
  PostgreSQL, and that it needs no secret and holds no write access.

### Modified Capabilities

None. The API contract, the schema and the test environment do not change; CI consumes the
existing `test-environment` behavior instead of altering it.

## Impact

- `.github/workflows/ci.yml` (new).
- `tests/test_ci_workflow.py` (new).
- `pyproject.toml` and `uv.lock`: `pyyaml` becomes an explicit development dependency, so the
  workflow test parses YAML through a declared dependency rather than a transitive one.
- `README.md` — a CI section with the badge and what the pipeline runs.
- `AGENTS.md` — §1 current state, §8 commands, a note on the CI contract.
- `docs/manual-testing-backlog.md` — the first run of the pipeline in GitHub.
