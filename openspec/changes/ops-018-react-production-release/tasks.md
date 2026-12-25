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

- 2026-12-25 17:57 UTC (local part of 1.1): `publish <40-hex sha>` added to
  `ops/react-production-trigger.sh` — the forced command now accepts exactly
  `<sha> <sha256> <bytes>` or `publish <sha>`; `--publish` verifies the staged
  manifest belongs to the requested SHA and execs the root-owned publisher copy
  with `--staged <fixed staging path>`. Smoke-verified on the build host with a
  fake `runuser`/publisher: valid publish dispatch, upload dispatch unchanged,
  and refusal of `publish`, `publish <sha> extra`, leading space, uppercase/short
  SHA, `publish $(id)`, `Publish <sha>`, foreign manifest, missing stage,
  missing publisher, malformed `--publish` arguments. `uv run ruff check .`
  passes. Pending (operator, task 1.1 remainder): install the updated
  root-owned wrapper, artifact helper and publisher copy on the VPS and verify
  the channel rejects invalid requests with the API deploy key unchanged.

## Workflow follow-up

- Archive only after the authorized real release and rollback evidence is recorded.
- `ops-019-selective-demo-release` builds its selection and orchestration on this manual
  release path.
