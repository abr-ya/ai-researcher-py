# Tasks

## 1. Bounded PostgreSQL startup

- [x] 1.1 Add a CI-only startup helper that pulls ECR Public first, falls back to Docker Hub with bounded retries, starts the disposable PostgreSQL on loopback port 5433 and waits for health; verify a mocked ECR failure followed by Docker Hub success.
- [x] 1.2 Cover both-image failure and database-health failure with offline helper tests; verify the helper exits nonzero before tests could start.

## 2. CI wiring

- [x] 2.1 Replace the GitHub-managed PostgreSQL service with the startup helper and unconditional cleanup step; update the workflow contract test and verify `TEST_DATABASE_URL` remains test-only, CI is secret-free and deployment-free, and the focused tests pass.
- [x] 2.2 Run Ruff and the relevant offline CI/helper tests; record command results and the limitation that a GitHub-hosted pull must be verified by the pull request CI run.

## Verification

2026-12-29, local branch candidate:

- `UV_CACHE_DIR=/tmp/ops027-uv-cache uv run --offline python -m unittest tests.test_ci_postgres_start -q`: 3 passed (ECR failure to Docker Hub success; both registries failing before container startup; unhealthy database removed).
- Called all 18 `test_*` functions in `tests.test_ci_workflow` directly: passed, including startup ordering, cleanup, loopback database URL, secret-free and deployment-free contracts. The normal pytest entry point cannot run offline without `TEST_DATABASE_URL` and its disposable PostgreSQL fixture.
- `UV_CACHE_DIR=/tmp/ops027-uv-cache uv run --offline ruff check .`: passed; `bash -n ops/ci-postgres.sh`: passed; `git diff --check`: passed.
- The local Docker daemon is inaccessible in this workspace. The real image pull, container health, and full pytest suite remain a hosted pull-request CI gate before merge; no production database or deployment was touched.

## Workflow follow-up

- Archive after the implementation and hosted CI checks have verified the change.
