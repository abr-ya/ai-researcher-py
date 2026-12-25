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
- [x] 1.2 Extend `.github/workflows/react-release.yml` with the `deliver` job using the
  `react-production` GitHub Environment, exact SHA/checksum/byte-size upload, the narrow
  publish operation, strict host-key checking, cleanup of temporary key files and
  required host/user/base URL metadata, without exposing repository application secrets
- [x] 1.3 Add bounded post-switch HTTPS verification (login page reachable, served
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
- 2026-12-25 (1.2): `deliver` job added to `.github/workflows/react-release.yml` —
  `needs: [package, verify]`, `environment: react-production`, read-only
  permissions, 15-minute timeout, non-cancelling `react-production` concurrency
  group. It re-checks out the exact SHA, re-verifies the downloaded artifact
  (SHA/checksum/byte-size), fails closed on missing Environment data, writes the
  Environment key and known_hosts to `600` runner-temp files with a `trap cleanup
  EXIT`, and performs exactly two fixed forced-command operations over strict
  SSH (`<sha> <sha256> <bytes>` with the archive on stdin; `publish <sha>`), each
  wrapped in `timeout --signal=TERM --kill-after=20s` and recording staged UTC
  times/durations as step outputs. Contract tests in
  `tests/test_react_release_workflow.py` cover the Environment scoping, the
  credential set (only `DEPLOY_SSH_KEY`/`DEPLOY_KNOWN_HOSTS` secrets plus
  host/user/base-URL vars), the exact upload/publish commands, strict
  host-key checking and key cleanup; package/verify remain secret-free and no
  application secret appears anywhere. Verified locally: YAML parses, every
  run step passes `bash -n`, `uv run ruff check .` clean. Live-run evidence is
  task 1.4.
- 2026-12-25 (1.3): post-switch verification added. The tracked Nginx site
  gained a public `location = /demo/manifest.json` (`Cache-Control: no-store`,
  no cookie gate); `ops/tests/nginx-demo-check.sh` now serves a fake manifest
  and checks it is public, names the current version and is never cached.
  `ops/react-release-verify.py` performs the four bounded checks (login page,
  served manifest source SHA, referenced assets, unauthorized `/api/demo/v1/session`
  rejection with the demo session error) with per-request deadlines, response
  size limits, no proxy and one JSON result. The `deliver` job gained
  `Verify the published demo over HTTPS` (script run under
  `timeout --signal=TERM --kill-after=10s 120`) and `Report release`
  (`always()`, no secrets) reporting requested/served SHA, completed stages
  with UTC times/durations and a final outcome that never claims success
  without a matching served identity. Behavioral checks ran against a loopback
  stub server: success, wrong served SHA, missing manifest (404), cacheable
  manifest, gateway answering 200 or the API-key error, broken asset, asset
  limit, unreachable login page, invalid arguments — all pass/fail as
  specified; a real `HTTPError`-on-4xx handling bug was found and fixed during
  these checks. `uv run ruff check .` clean; workflow steps pass `bash -n`;
  the report heredoc compiles. Missing-previous-version rollback behavior
  stays covered by the existing
  `tests/test_demo_hosting.py::test_rollback_rejects_bad_arguments_and_unknown_versions`.
- 2026-12-25 (2.1, documentation part): `docs/ci-cd/react-demo-release.md` written —
  operator prerequisites (updating the root-owned trigger, the renamed artifact
  helper and the new root-owned publisher copy; the public
  `/demo/manifest.json` site update), the `react-production` Environment
  table (`DEPLOY_SSH_KEY`/`DEPLOY_KNOWN_HOSTS` secrets, host/user/base-URL
  variables, no application secrets), the one-button release procedure,
  verification/rollback commands, staging cleanup and the
  previous-version retention rule. `docs/ci-cd/deployment.md` §7a and the
  §10 operating table now point to it (the local build-and-copy path is
  marked as the emergency route). Contract needles added to
  `tests/test_demo_hosting.py`. The "commands run as written" verification
  and the checkbox close with the task 1.4 release evidence.

## Workflow follow-up

- Archive only after the authorized real release and rollback evidence is recorded.
- `ops-019-selective-demo-release` builds its selection and orchestration on this manual
  release path.
