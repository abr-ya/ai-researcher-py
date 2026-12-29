# Tasks

## 1. Bounded PostgreSQL startup

- [ ] 1.1 Add a CI-only startup helper that pulls ECR Public first, falls back to Docker Hub with bounded retries, starts the disposable PostgreSQL on loopback port 5433 and waits for health; verify a mocked ECR failure followed by Docker Hub success.
- [ ] 1.2 Cover both-image failure and database-health failure with offline helper tests; verify the helper exits nonzero before tests could start.

## 2. CI wiring

- [ ] 2.1 Replace the GitHub-managed PostgreSQL service with the startup helper and unconditional cleanup step; update the workflow contract test and verify `TEST_DATABASE_URL` remains test-only, CI is secret-free and deployment-free, and the focused tests pass.
- [ ] 2.2 Run Ruff and the relevant offline CI/helper tests; record command results and the limitation that a GitHub-hosted pull must be verified by the pull request CI run.

## Workflow follow-up

- Archive after the implementation and hosted CI checks have verified the change.
