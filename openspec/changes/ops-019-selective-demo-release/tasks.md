# Tasks

Coarse DEP-level breakdown per `docs/ci-cd/automatic-demo-deployment-backlog.md`.
Deliberately undetailed: implementation starts only after
`ops-017-automatic-demo-deployment` and `ops-018-react-production-release` archive, and
the breakdown is expanded at apply time (`openspec instructions apply`) using the DEP-001
audit artifact and the release state those changes actually produced.

## 1. Target selection and orchestration (DEP-005)

- [ ] 1.1 Record per-component last-deployed release state from each successful release
  job and verify a missing or non-ancestor state fails closed instead of guessing
- [ ] 1.2 Implement the selection head job (range diff against audited path sets,
  docs-only detection, serialization and stale-release rejection) and verify
  frontend-only, backend-only, combined, docs-only and multi-commit cases plus the
  failed-release-still-pending case on disposable infrastructure
- [ ] 1.3 Make the API publish/deploy gate selective while preserving mandatory CI and
  the reviewed manual redeploy, and verify the audited `release.yml` semantics survive
  the change
- [ ] 1.4 Order combined releases (API first, demo compatibility then publication) and
  verify an API failure never switches the demo and a demo failure restores the previous
  pointer

## 2. Smoke, rollback and reporting (DEP-006)

- [ ] 2.1 Extend the automatic demo release with HTTPS smoke (login page, served
  revision, assets, gateway rejection) and per-component rollback, and verify a simulated
  failure restores the prior frontend with the API and database untouched
- [ ] 2.2 Report both components' revisions and outcomes separately with staging cleanup
  and a retention policy, and verify a real authorized selective release is recorded as
  acceptance evidence

## Workflow follow-up

- Do not start implementation before `ops-017-automatic-demo-deployment` and
  `ops-018-react-production-release` are archived.
- Archive only after the authorized real selective release evidence is recorded.
