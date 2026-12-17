# Tasks

## 1. Restricted server trigger

- [x] 1.1 Implement a tracked forced-command entrypoint with strict full-SHA and project-digest parsing, fixed paths and privilege drop; verify automated tests reject extra arguments, shell syntax, forwarding and any non-project operation without invoking the release path.
- [x] 1.2 Coordinate checkout update with the existing host release lock, require a clean fast-forward to the requested current `master` SHA, and verify in a disposable checkout that stale, unknown and concurrent requests cannot migrate or switch the service while a valid request can proceed.
- [x] 1.3 Verify the pulled candidate's OCI revision matches the requested SHA before migrations, retaining the existing digest, migration and rollback gates; run focused tests for matching and mismatched revision. The Linux/Docker `ops/tests/deploy-check.sh --core` manual gate is deferred to `manual-008-deploy-check-core-ops-011` in `docs/manual-testing-backlog.md`.
- [x] 1.4 Document the fixed wrapper installation, ownership, sudoers rule, forced-key options and manual recovery path in `docs/ci-cd/deployment.md`; verify each documented path and command against the disposable setup.

## 2. Production access setup

- [x] 2.1 Install the dedicated account, root-owned wrapper and a new SSH key on the VPS without changing host-wide SSH/firewall policy; verify file ownership, account groups, sudo scope and a baseline comparison of `sshd -T` policy.
- [x] 2.2 Test the key before registering it in GitHub: verify the authorized release handshake and reject an interactive shell, arbitrary command, forwarding, invalid digest and stale SHA; confirm the running digest and database revision remain unchanged after rejection and record redacted results in this file.
- [x] 2.3 Verify the server SSH host key over the existing trusted operator connection, then configure the `production` GitHub Environment with the dedicated private key, verified `known_hosts`, host/user metadata and `master` deployment branch restriction; confirm only the deployment job can reference the key and no key material appears in repository files or logs.

## 3. Release workflow and reporting

- [x] 3.1 Add a bounded deployment job after successful publication, with the full verified-`master` gate, exact SHA/digest handoff, production Environment, non-cancelling serialization and strict host-key checking; extend `tests/test_release_workflow.py` and `tests/test_ci_workflow.py` to reject unsafe gates, secret exposure and incorrect identity or concurrency, then run both test files.
- [x] 3.2 Report UTC outcome, SHA, digest, publish/build and VPS pull timings, cache status, final HTTPS smoke time and CI-created-to-verified-production seconds only on success; verify success and failure formatting with a disposable SSH target, including an explicit failed result after rollback.
- [x] 3.3 Update the runbook with Environment configuration, automatic release observation and key revocation or manual digest recovery; verify the commands and names against the configured Environment and repository workflow.

## 4. Pre-merge integration gate

- [x] 4.1 Run the strict OpenSpec validator, Ruff, focused workflow tests; record exact commands and pass/fail results below, and verify no untracked secret or private key entered the working tree. The Linux/Docker `ops/tests/deploy-check.sh --core` check is deferred to `manual-008-deploy-check-core-ops-011` in `docs/manual-testing-backlog.md`.
- [x] 4.2 Exercise the complete candidate workflow against a disposable SSH/deployment target using a valid published SHA/digest and rejected PR, failed-CI, stale-SHA, malformed-digest and connection-failure cases; record that only the valid case invokes the guarded release and that every failure remains visible without claiming production success.

## Verification record

Fill in commands, UTC time and results while implementing. No task above is complete on the basis of this plan alone.

### Stage 2 — production access setup (2026-12-17T20:01Z)

- Installed the tracked `ops/release-trigger.sh` as root-owned
  `/usr/local/sbin/ai-researcher-release-trigger` (`root:root`, `0755`, SHA-256
  `a9c0a964ac4da7776c4b32e8560679d5bb5c1ef3fd488ab5a4fd7d3241739184`).
- Created `github-deploy` without a password, only in its own group (no `sudo` or
  `docker`); installed its single forced-command `authorized_keys` entry with `restrict`
  and `command="/usr/bin/sudo -n /usr/local/sbin/ai-researcher-release-trigger"`
  (`home 750`, `.ssh 700`, `authorized_keys 600`) and the sudoers drop-in
  `/etc/sudoers.d/ai-researcher-release-trigger` (`root:root`, `0440`) allowing only the
  wrapper with `env_keep += "SSH_ORIGINAL_COMMAND"`. `visudo -c` passed and
  `sudo -l -U github-deploy` listed only that command.
- Baseline and post-setup `sudo sshd -T` matched: no host-wide SSH or firewall policy was
  changed. An old untracked smoke report in the deploy checkout was covered by a local
  `/opt/ai-researcher/.git/info/exclude` entry so the trigger's clean-checkout check could
  work before the `ops-011` `.gitignore` change is merged.
- Host key verification: the ed25519 key fingerprint read over the trusted operator
  session matched the existing workstation `known_hosts` entry and the independent
  `ssh-keyscan` output; a verified one-line `known_hosts` value was produced for the
  Environment secret. Key material and host fingerprint are not recorded here.
- Dedicated-key checks (with the verified `known_hosts` and strict host-key checking):
  no command refused (`64`); PTY refused (`255`); arbitrary command refused (`64`); tag,
  wrong project digest and extra argument refused (`64`); port forwarding failed (`255`);
  syntactically valid stale SHA stopped at `stale request ... nothing was changed` (`1`).
  Before/after each rejection the checkout `HEAD`, `release-state.json` SHA-256, running
  container image ID/digest/`StartedAt`, Alembic revision and `/health/ready` were
  unchanged; the stale check only performed a read-only `git fetch` updating the
  remote-tracking ref.
- Configured and confirmed in the GitHub UI: Environment `production` restricted to the
  selected branch `master`; Environment secrets `DEPLOY_SSH_KEY` and
  `DEPLOY_KNOWN_HOSTS`; Environment variables `DEPLOY_HOST` and `DEPLOY_USER`. No
  `DEPLOY_*` repository-level secrets; CI and the publication job do not reference the
  `production` Environment or deployment secrets. Secret contents were confirmed by the
  operator as pasted; live workflow use is verified in stage 3 and `ops-012`.
- Full reproduction notes without sensitive values:
  `docs/ci-cd/release-trigger-host-setup-report.md` and
  `docs/ci-cd/release-trigger-github-environment.md`.

### Stage 3 — release workflow and reporting (2026-12-17T20:08Z)

- Added the `deploy` job to `.github/workflows/release.yml`: it needs `publish`, repeats the
  full successful-`master` push gate, requires `needs.publish.result == 'success'` and a
  non-empty digest, uses `environment: production`, read-only `actions: read` permission,
  a 15-minute timeout, and job concurrency group `production` with
  `cancel-in-progress: false`. The deploy step validates the exact published SHA and
  project digest, writes the Environment-scoped key and verified `known_hosts` to runner
  temp files (`600`, cleaned on exit), and runs bounded `ssh` with strict host-key
  checking, `BatchMode=yes`, `IdentitiesOnly=yes`, `UpdateHostKeys=no` and the single
  remote argument `"<sha> <digest>"`. Publisher timings are exposed as job outputs.
- `ops/deploy.sh` now emits `HOST_RELEASE_RESULT=<json>` on stdout alongside its existing
  `deploy-log.jsonl` record and records `smoke_finished_utc` on success. The deploy job
  validates the structured host result against the digest; the `always()` summary renders
  SHA, digest, UTC timestamps, build/push times, VPS pull timing/cache status, migration,
  smoke and readiness timings, and computes CI-created-to-verified-production seconds only
  on success. Failed releases and successful rollbacks report `Result: failed` with the
  rollback state and no successful end-to-end duration.
- Updated `docs/ci-cd/deployment.md` §8d and the GitHub Environment setup checklists with
  the configured Environment name/secrets/variables, automatic release observation,
  summary fields, key rotation/revocation and manual digest recovery.
- Checks run: `uv run ruff check .` (passed); `openspec validate
  ops-011-auto-deployment --strict` (valid); `uv run pytest --noconftest
  tests/test_release_workflow.py tests/test_ci_workflow.py tests/test_deploy_script.py
  -q` (57 passed, 1 Linux-only fake-SSH deploy-step test skipped on this Windows host;
  summary formatting success/failure/rollback tests passed, and the deploy step was also
  exercised with a fake SSH executable on the local Git Bash target).

### Stage 1 and PR CI (2026-12-17)

- PR #20 (`ops-011-auto-deployment`) `CI` workflow run after synchronize: **Success**
  in 48 s (full suite + Ruff). This verifies the stage 1 forced-command, checkout/lock,
  documentation and focused OCI revision tests on Linux/PostgreSQL.
- The local non-Docker focused checks on this workstation passed (`ruff`, `openspec
  validate --strict`, 57 passed / 1 Linux-only skip).

### Stage 4 — pre-merge integration gate (2026-12-17)

- `4.1`: `openspec validate ops-011-auto-deployment --strict` passed, `uv run ruff check .`
  passed, focused workflow/script tests passed (`57 passed, 1 skipped` locally; full Linux
  PR CI passed). The secret scan found no private key or deployment secret material in the
  working tree. The Docker/Linux `ops/tests/deploy-check.sh --core` run is deliberately
  deferred to `manual-008-deploy-check-core-ops-011` (High priority) in
  `docs/manual-testing-backlog.md`; it is the only deferred check from this change.
- `4.2`: a disposable local harness evaluated the actual `release.yml` job gates and
  exercised the candidate deploy step against a fake SSH/deployment target with the real
  published `be298cbec02b07304b4ba51a91d533d13e066aaf` /
  `ghcr.io/abr-ya/ai-researcher-py@sha256:5e8edf49736aaab614cdaac4a382a5a72a431a0365e82ad7b79cd18a9b06350c`
  identity:
  - valid: publish=True, deploy=True; deploy step exit 0; SSH invoked once; summary
    `Result: success` with elapsed seconds;
  - PR: publish=False, deploy=False; deploy step not invoked;
  - failed CI: publish=False, deploy=False; deploy step not invoked;
  - stale SHA: gate open, SSH invoked once, exit 1, summary
    `Result: failed (exit code 1)` and no success duration;
  - malformed digest: gate open, SSH invoked zero times, exit 1, summary
    `Result: failed (not completed)`;
  - connection failure: gate open, SSH invoked once, exit 255, summary
    `Result: failed (exit code 255)`.
  Only the valid case invoked the guarded release path; every failure remained visible and
  did not claim production success. Production was not contacted.

## Workflow follow-up

- Archive `ops-011` on its branch only after every tracked task passes; request approval for each commit and merge separately.
- In `ops-012-first-automatic-release`, verify the first successful merged `master` workflow reaches external HTTPS with the same SHA/digest and record the first automatic timing baseline.
- In `ops-013-release-verification`, run repeated-release and extended recovery checks separately.
