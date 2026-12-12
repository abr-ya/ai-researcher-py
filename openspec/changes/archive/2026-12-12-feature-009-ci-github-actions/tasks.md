# Tasks

## 1. The workflow

- [x] 1.1 Add `.github/workflows/ci.yml`: triggers for a push to `master` and a pull request
  against `master`, a concurrency group that cancels a superseded run, `permissions:
  contents: read`, one job on `ubuntu-24.04` with a timeout.
  Verify: the YAML parses and the workflow contract test passes.
- [x] 1.2 Add the PostgreSQL service (`postgres:17-alpine`, `5433:5432`, `pg_isready` health
  check) and the steps: checkout, `astral-sh/setup-uv` with Python 3.13 and the cache,
  `uv sync --locked`, `uv run ruff check .`, `uv run pytest` with `TEST_DATABASE_URL`.
  Verify: the same commands run locally against the container and produce a green suite.
- [x] 1.3 Confirm the pipeline needs no secret.
  Verify: the workflow contains no `secrets.` reference and no `DATABASE_URL`.

## 2. The contract test

- [x] 2.1 Add `pyyaml` to the development dependency group and refresh `uv.lock`.
  Verify: `uv sync --locked` succeeds and `uv run python -c "import yaml"` works.
- [x] 2.2 Add `tests/test_ci_workflow.py` covering the triggers, the locked install, the Ruff
  and pytest steps, the PostgreSQL service, the read-only token and the absence of secrets.
  Verify: `uv run pytest tests/test_ci_workflow.py -q` is green, and a deliberate edit that
  removes `TEST_DATABASE_URL` from the workflow makes it fail.

## 3. Documentation

- [x] 3.1 Add a CI section to `README.md`: what the pipeline runs, the badge, and the local
  commands that mirror it.
  Verify: the commands of the section match the workflow file.
- [x] 3.2 Update `AGENTS.md`: the current state of MVP 0.1, the CI commands and the rule that
  the pipeline must not depend on a secret.
  Verify: the statements match the workflow and the tests.
- [x] 3.3 Record the first real run in `docs/manual-testing-backlog.md` as a manual check.
  Verify: the row names the change, the steps and the expected result.

## 4. Final gate

- [x] 4.1 `uv run ruff check .`, the full suite against the test database and
  `openspec validate feature-009-ci-github-actions --strict`.

## Verification

| Check | Result |
|---|---|
| workflow contract test | `uv run pytest tests/test_ci_workflow.py -q` — `11 passed` |
| the contract catches a regression | removing `TEST_DATABASE_URL` from the workflow made two tests fail; the file was restored |
| the same commands run locally | `uv run ruff check .` — `All checks passed!`; the suite against the container — `170 passed` |
| full suite | `170 passed, 1 warning` (the Starlette `httpx2` deprecation) |
| `uv run ruff check .` | `All checks passed!` |
| `openspec validate feature-009-ci-github-actions --strict` | valid |
| first run in GitHub Actions | deferred to `manual-004` — only GitHub can execute the workflow |
