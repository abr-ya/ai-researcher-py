# ops-011-auto-deployment — Feature Report

Date: 2026-12-17

## Goal

Enable automatic production deployment of the exact image digest published for a verified
`master` commit after successful CI, while keeping production credentials tightly
restricted, rejecting stale or mismatched identities, preserving the existing guarded
release and rollback behavior, and reporting a complete release outcome.

## What changed

### 1. Restricted server release trigger (`ops/release-trigger.sh`)

- Added a tracked forced-command entrypoint installed as root-owned
  `/usr/local/sbin/ai-researcher-release-trigger`.
- Accepts exactly one input from `SSH_ORIGINAL_COMMAND`:
  - a full lowercase 40-character commit SHA;
  - the project digest `ghcr.io/abr-ya/ai-researcher-py@sha256:<64 lowercase hex>`.
- Rejects extra arguments, shell metacharacters, tags, other repositories, malformed
  values, and arbitrary commands before invoking the release path.
- Drops privileges to the existing `deploy` account with a clean environment and fixed
  paths.
- Coordinates checkout updates with the existing host release lock:
  - requires a clean `master` checkout;
  - verifies remote `refs/heads/master` equals the requested SHA;
  - fast-forwards only to that exact commit;
  - hands the held lock to `ops/deploy.sh` via an opt-in inherited-descriptor contract.
- Manual `ops/deploy.sh` invocations still acquire the lock themselves.

### 2. Release identity and lock coordination in `ops/deploy.sh`

- Added `DEPLOY_LOCK_HELD=1` handling, confirming fd 9 references the lock file and
  actually holds the lock.
- Added `DEPLOY_EXPECTED_SHA` verification of the pulled image's
  `org.opencontainers.image.revision` label before any migration or service switch,
  including the idempotent retry path.
- The automatic path never passes `--rollback-compatible`; schema-changing releases still
  stop for operator proof on the Neon `dev` branch.
- Added structured stdout output `HOST_RELEASE_RESULT=<json>` alongside the existing
  `.deploy/deploy-log.jsonl` record and records `smoke_finished_utc` on successful external
  HTTPS smoke.
- Ignored `ops/smoke-report-*.txt` so smoke reports do not dirty the checkout required by
  the automatic trigger.

### 3. Production access setup

- Installed the root-owned wrapper and created the dedicated `github-deploy` account:
  - no password, sudo, Docker, or repository write access;
  - only its own group.
- Installed a single `authorized_keys` line with `restrict` and forced command:
  `sudo -n /usr/local/sbin/ai-researcher-release-trigger`.
- Added the narrow sudoers rule:
  - preserves only `SSH_ORIGINAL_COMMAND`;
  - allows only the root-owned trigger.
- Verified the server SSH host key over the trusted operator connection and against
  existing `known_hosts` and `ssh-keyscan` fingerprints.
- Verified rejections with the dedicated key:
  - no command, arbitrary command, PTY, tag, foreign repository, extra arguments, and
    port forwarding were rejected;
  - a syntactically valid stale-SHA request stopped at `stale request`;
  - checkout `HEAD`, `release-state.json`, container identity, database revision, and
    readiness remained unchanged.
- No host-wide SSH or firewall policy was changed.
- Configured GitHub Environment `production`:
  - restricted to branch `master`;
  - secrets: `DEPLOY_SSH_KEY`, `DEPLOY_KNOWN_HOSTS`;
  - variables: `DEPLOY_HOST`, `DEPLOY_USER=github-deploy`.

### 4. GitHub release workflow

Extended `.github/workflows/release.yml` with a `deploy` job after `publish`:

- Runs only after a successful CI run for a push to `master`, with
  `needs.publish.result == 'success'` and a non-empty validated digest.
- Uses `environment: production`, read-only `actions: read`, a 15-minute timeout, and
  repository-wide concurrency group `production` with `cancel-in-progress: false`.
- Validates that the published SHA matches the verified CI head SHA and that the digest
  belongs to the project GHCR repository.
- Writes the Environment-scoped key and verified `known_hosts` to restricted temporary
  files with cleanup on exit.
- Connects with:
  - `StrictHostKeyChecking=yes`;
  - isolated `UserKnownHostsFile`;
  - `GlobalKnownHostsFile=/dev/null`;
  - `BatchMode=yes`, `IdentitiesOnly=yes`;
  - `UpdateHostKeys=no`;
  - bounded `timeout`.
- Sends exactly `"<sha> <digest>"` as the forced command argument.
- Captures bounded SSH output and validates the structured host result against the
  requested digest.
- Adds an `always()` GitHub summary with:
  - SHA, digest, UTC timestamps;
  - build and registry-push timings;
  - VPS pull timing and cache status;
  - migration, readiness/health, and external HTTPS smoke results;
  - on success only: elapsed seconds from CI `created_at` to verified production smoke
    completion.
- A failed release or successful rollback remains a failed job, reports `Result: failed`
  with rollback state, and has no successful end-to-end duration.
- Publisher metrics are passed as job outputs rather than scraped from logs.

### 5. Documentation and tests

- Updated `docs/ci-cd/deployment.md` with the automatic release path, Environment
  configuration, observation, rotation/revocation, and manual recovery.
- Added sanitized setup and reproduction reports:
  - `docs/ci-cd/release-trigger-host-setup-report.md`
  - `docs/ci-cd/release-trigger-github-environment.md`
- Extended tests:
  - forced-command parsing, lock handoff, checkout/push race cases;
  - OCI revision matching/mismatch;
  - workflow gates, Environment/secret isolation, permissions, concurrency;
  - strict SSH invocation and disposable fake SSH target;
  - summary formatting for success, failed release, rollback, and missing host result.
- Updated `tasks.md` with stages 1–3 implementation records and stage 2/3 checkboxes.

## Commits

- `e81982f feat(deploy): add restricted release trigger for ops-011 stage 1`
- `11db218 docs(deploy): record ops-011 stage 2 setup`
- `d980d96 feat(ci): add production deploy job for ops-011 stage 3`

## Verification status

Completed:

- SSH authentication, forced-command restrictions, stale-SHA rejection, and unchanged
  production state verified on the VPS.
- Host key fingerprints matched across trusted session, existing `known_hosts`, and
  `ssh-keyscan`.
- `uv run ruff check .` passed.
- `openspec validate ops-011-auto-deployment --strict` passed.
- PR #20 `CI` run after synchronize: **Success** in 48 s (full suite + Ruff on
  Linux/PostgreSQL).
- Focused workflow/script tests: 57 passed, 1 Linux-only fake-SSH test skipped on the
  Windows workstation; summary formatting success/failure/rollback tests passed, and the
  deploy step was exercised against a local fake SSH target.
- Stage 4.2 disposable harness: valid published SHA/digest reached the guarded release
  once and rendered `Result: success` with elapsed seconds; PR and failed-CI gates stayed
  closed; stale SHA, malformed digest and connection failure all failed visibly with no
  production success.

Deferred check:

- `manual-008-deploy-check-core-ops-011` in `docs/manual-testing-backlog.md` (High
  priority): run `ops/tests/deploy-check.sh --core` on a Linux host with Docker (not the
  shared production VPS) to reconfirm the manual release path. This is the only deferred
  check from `ops-011`; all tasks in `openspec/changes/ops-011-auto-deployment/tasks.md`
  are closed.

Remaining after archive/merge:

- Archive `ops-011` and merge; then `ops-012` records the first live automatic release and
  timing baseline, and `ops-013` verifies repeatability/recovery.
