# Tasks

Coarse DEP-level breakdown per `docs/ci-cd/automatic-demo-deployment-backlog.md`.
Scope decision 2026-12-26: this change implements and verifies the selective release
mechanism with offline unit and workflow-contract tests; authorized live selective-release
acceptance evidence, isolated live failure/recovery checks and operational-readiness
sign-off are deferred to `ops-022-selective-demo-release-live-acceptance` (medium priority).
Expand the implementation details at apply time against the DEP-001 audit artifact
(`docs/ci-cd/demo-deployment-audit.md`).

## 1. Target selection and orchestration (DEP-005)

- [ ] 1.1 Record per-component last-deployed release state from each successful release
  job, define the operator seeding of the currently deployed API and demo revisions
  (`9e2f542...`) as an enabling prerequisite, and verify with unit tests that a missing or
  non-ancestor state fails closed instead of guessing.
- [ ] 1.2 Implement the selection head job (range diff against the audited path sets,
  docs-only detection, serialization and stale-release rejection) and verify
  frontend-only, backend-only, combined, docs-only, multi-commit, failed-release-still-pending,
  unknown-ancestry/missing-state and stale-release cases with offline unit tests.
- [ ] 1.3 Make the API publish/deploy gate selective while preserving mandatory CI and
  the reviewed manual redeploy, and verify with workflow-contract tests that the audited
  `release.yml` semantics survive the change.
- [ ] 1.4 Order combined releases (API first, demo compatibility then publication) and
  verify with unit/workflow-contract tests that an API failure never switches the demo and
  a demo failure restores the previous pointer; live failure drills are deferred to
  `ops-022`.

## 2. Reporting and automatic demo wiring (DEP-006–DEP-007)

- [ ] 2.1 Wire automatic demo release into the selective release pipeline using the
  existing artifact/delivery/publication components and implement the HTTPS smoke and
  per-component rollback wiring; verify the code paths with offline unit/contract tests.
  Live HTTPS smoke and rollback behavior are exercised under `ops-022`.
- [ ] 2.2 Report both components' revisions and outcomes separately and document the
  staging cleanup and retention policy; verify the report/cleanup code with offline tests.
  Record the authorized real selective release as acceptance evidence under `ops-022`.

## Workflow follow-up

- Live selective-release acceptance, isolated failure/recovery checks, staging cleanup and
  retention evidence, and operational-readiness sign-off are tracked in
  `ops-022-selective-demo-release-live-acceptance` (`openspec/backlog.md`, medium priority).
- Archive this change after the implementation and offline/contract tests pass; keep the
  existing manual API/demo release paths available until `ops-022` records the live
  evidence.
