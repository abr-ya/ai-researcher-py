# Proposal

## Why

After `ops-017-automatic-demo-deployment` builds/delivers the sealed artifact and
`ops-018-react-production-release` wires the manual one-command release and HTTPS
verification, the demo deploys through a verified path - but a human still presses the
button on every `master` update, and
every such update deploys the API image whether or not the API changed. The remaining gap
is orchestration: deciding, per `master` update, which components actually need a release
(API, demo, both or neither), running those releases automatically in a safe order, and
reporting the result per component — so a frontend-only fix reaches testers in minutes
without touching the API, its database, or its release state, and a failed release can
never leave an unverified demo active or hide pending changes. The authorized live
selective-release acceptance evidence is deferred to
`ops-022-selective-demo-release-live-acceptance`.

## What Changes

- Select deployment targets from the changes since each component's last successfully
  deployed revision — not merely `HEAD~1` or the latest push — covering all relevant
  build inputs and shared dependencies; documentation-only updates deploy nothing
  (DEP-005).
- Gate on the existing mandatory CI and required status checks; a failed or skipped
  release must not hide pending changes; unknown ancestry or missing release state fails
  closed with a reviewed full release as the reconciliation path; stale releases are
  rejected and production releases stay serialized without cancelling an in-progress host
  transaction (DEP-005).
- Extend the existing automatic API release semantics from "every verified `master` push
  deploys the API" to "every verified `master` push **whose changes affect API runtime
  inputs** deploys the API" — after auditing the current workflow semantics; a reviewed
  manual redeploy option remains available for either component (DEP-005).
- Orchestrate combined releases in a fixed order — API first, then demo compatibility
  verification and publication; an API failure never switches the demo; a demo failure
  restores the previous demo pointer and keeps the API only if compatible with the
  restored demo (DEP-005).
- Verify every automatic demo release over HTTPS — login page, served revision,
  referenced assets, the protected gateway rejecting unauthorized requests — and restore
  the prior frontend on simulated failure without touching the API or the database for
  a frontend-only release; database migrations are never reversed automatically (DEP-006).
- Report both component revisions and outcomes separately, and keep a documented staging
  cleanup and retention policy (DEP-007).
- Keep verification implementation-focused: selection and orchestration logic plus workflow
  contracts are covered by offline unit/contract tests, while the authorized real selective
  release, isolated live failure/recovery checks and operational-readiness evidence are
  deferred to `ops-022-selective-demo-release-live-acceptance`.

Out of scope: the delivery/publication mechanics built by `ops-017` and the manual
release wiring/HTTPS verification built by `ops-018-react-production-release`, host key
provisioning and Nginx configuration, tester management, paid-endpoint smoke checks
without explicit budget/authorization, any automatic reversal of database migrations, and
the live operational acceptance of the selective path (authorized real selective releases,
live failure/rollback evidence, cleanup/retention evidence) tracked in
`ops-022-selective-demo-release-live-acceptance`.

## Capabilities

### New Capabilities

- `automatic-demo-deployment`: when a verified `master` update triggers a release, which
  components are selected and deployed, in what order, with which verification, rollback
  and per-component reporting guarantees.

### Modified Capabilities

- `automatic-image-deployment`: the trigger requirement narrows — a verified `master`
  publication deploys the API automatically only when the update affects the API's
  runtime inputs; frontend-only and documentation-only updates no longer deploy the API.
  Serialization, identity checks, the guarded path and reporting are unchanged.

## Impact

- Layer: `ci`, `deploy`, `docs`. No application code (`app/`) changes.
- `.github/workflows/release.yml`: target selection and orchestration around the existing
  publish/deploy jobs; the guarded host paths (`ops/deploy.sh`,
  `ops/release-trigger.sh`, `ops/publish-demo.sh`) are reused, not replaced.
- Host release state (`.deploy/`): gains per-component last-deployed revision records.
- Planning source: `docs/ci-cd/automatic-demo-deployment-backlog.md`
  (DEP-005–DEP-007 of the automatic demo deployment plan); deferred live acceptance:
  `ops-022-selective-demo-release-live-acceptance` in `openspec/backlog.md` (medium priority).
