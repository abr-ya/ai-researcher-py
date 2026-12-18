# Proposal

## Why

The restricted automatic release trigger of `ops-011` is merged, and its merge push to `master`
(`c5ed814`, PR #20) has already produced the first end-to-end automatic release: CI passed, the
image was published, and the GitHub `deploy` job reported success against production
(2026-12-18 19:32–19:35 UTC). That release and the delivery baseline it produced are not yet
verified, recorded or reflected in the specs and runbook — the `production-deployment` spec still
describes operator-driven cutovers, and the automatic path was gated live before `ops-011`
merged.

## What Changes

- Verify the first automatic release after the `ops-011` merge: confirm that the successful
  `master` CI run for `c5ed814` published and automatically deployed the same SHA and digest,
  that the running production image matches that digest, and that readiness and the external
  HTTPS smoke passed (the `deploy` job's own gates already assert this; the operator re-checks
  the run summary and the live service).
- Record the first automatic timing baseline in the change artifacts and the deployment runbook:
  build seconds, registry push seconds, VPS pull seconds and cache status, final smoke time, and
  the CI-created-to-verified-production duration, with UTC timestamps, SHA and digest.
- Confirm the exclusions with workflow evidence and the existing contract tests: pull requests
  and failed CI runs deploy nothing and never reach the deployment credential.
- Update the `production-deployment` spec: after the first verified automatic release, a
  successful publication of a verified `master` commit is released to production automatically;
  the manual `ops/deploy.sh` path remains the emergency route.

Out of scope: repeated-release repeatability checks, rollback and failure drills, the extended
matrix and operations closure (`ops-013-release-verification`); the deferred Linux/Docker
`deploy-check.sh --core` gate (`manual-008`); key rotation; any change to the API, the database
schema or the application code; and any new workflow logic — the pipeline that already ran is
only verified and documented, not modified.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `production-deployment`: production's normal release path becomes automatic — a successful
  publication of a verified `master` commit is deployed through the restricted trigger without
  operator action, and the first such release is verified live and recorded as the delivery
  baseline.

## Impact

Affected layers: `deploy` and `docs`. No application code, API contract, database schema or
workflow logic changes. The verification reads GitHub Actions run data (API-visible timestamps
plus the operator-authenticated run summary for digest and per-stage timings) and the production
service state; the results land in `docs/ci-cd/deployment.md` (§8d baseline), the change
artifacts and the `openspec/backlog.md` row for `ops-012`. The contract tests
(`tests/test_release_workflow.py`, `tests/test_release_trigger.py`, `tests/test_ci_workflow.py`)
are re-run as the mechanical half of the exclusion confirmation.
