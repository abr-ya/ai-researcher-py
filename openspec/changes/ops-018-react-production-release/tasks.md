# Tasks

Remainder of the original `ops-017-automatic-demo-deployment` manual release work, split
out so `ops-017` can close on artifact packaging, restricted staging and staged
publication. Implementation starts after `ops-017` is archived.

## 1. Manual release wiring and post-switch verification

- [ ] 1.1 Add the narrow `publish <40-hex sha>` operation to the root-owned
  `ops/react-production-trigger.sh` (refusing arbitrary text, paths and extra arguments),
  install the updated root-owned wrapper, artifact helper and `publish-demo.sh` copy on
  the VPS, and verify the channel rejects invalid requests while the API deploy key and
  account remain unchanged
- [ ] 1.2 Extend `.github/workflows/react-release.yml` with the `deliver` job using the
  `react-production` GitHub Environment, exact SHA/checksum/byte-size upload, the narrow
  publish operation, strict host-key checking, cleanup of temporary key files and
  required host/user/base URL metadata, without exposing repository application secrets
- [ ] 1.3 Add bounded post-switch HTTPS verification (login page reachable, served
  `/demo/manifest.json` source SHA equals requested SHA, referenced assets resolve,
  unauthorized `/api/demo/` gateway rejected) and an `always()` summary with requested
  and served SHA, completed stages/timings and final outcome; verify success, failure and
  missing-previous-version behavior with disposable/contract tests
- [ ] 1.4 Configure the `react-production` Environment (branch `master`, dedicated
  private key, verified known_hosts, host/user/base URL), activate demo hosting on the
  VPS per runbook Section 7a, and record a real authorized release publishing the
  requested SHA with requested/served SHA and timings plus rollback evidence restoring a
  previous published version while the API container, database and API deployment state
  remain unchanged

## 2. Documentation and retention

- [ ] 2.1 Document the manual release procedure, `react-production` Environment
  configuration, staging cleanup and retention policy, verification/rollback steps and
  operator activation prerequisites in `docs/ci-cd/`; verify the documented commands run
  as written

## Verification

Fill in exact commands, UTC times and redacted results while implementing.

## Workflow follow-up

- Archive only after the authorized real release and rollback evidence is recorded.
- `ops-019-selective-demo-release` builds its selection and orchestration on this manual
  release path.
