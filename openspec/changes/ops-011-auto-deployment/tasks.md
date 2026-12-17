# Tasks

## 1. Restricted server trigger

- [ ] 1.1 Implement a tracked forced-command entrypoint with strict full-SHA and project-digest parsing, fixed paths and privilege drop; verify automated tests reject extra arguments, shell syntax, forwarding and any non-project operation without invoking the release path.
- [ ] 1.2 Coordinate checkout update with the existing host release lock, require a clean fast-forward to the requested current `master` SHA, and verify in a disposable checkout that stale, unknown and concurrent requests cannot migrate or switch the service while a valid request can proceed.
- [ ] 1.3 Verify the pulled candidate's OCI revision matches the requested SHA before migrations, retaining the existing digest, migration and rollback gates; run focused tests for matching and mismatched revision, then run `ops/tests/deploy-check.sh --core` to confirm the manual route still works.
- [ ] 1.4 Document the fixed wrapper installation, ownership, sudoers rule, forced-key options and manual recovery path in `docs/ci-cd/deployment.md`; verify each documented path and command against the disposable setup.

## 2. Production access setup

- [x] 2.1 Install the dedicated account, root-owned wrapper and a new SSH key on the VPS without changing host-wide SSH/firewall policy; verify file ownership, account groups, sudo scope and a baseline comparison of `sshd -T` policy.
- [x] 2.2 Test the key before registering it in GitHub: verify the authorized release handshake and reject an interactive shell, arbitrary command, forwarding, invalid digest and stale SHA; confirm the running digest and database revision remain unchanged after rejection and record redacted results in this file.
- [x] 2.3 Verify the server SSH host key over the existing trusted operator connection, then configure the `production` GitHub Environment with the dedicated private key, verified `known_hosts`, host/user metadata and `master` deployment branch restriction; confirm only the deployment job can reference the key and no key material appears in repository files or logs.

## 3. Release workflow and reporting

- [ ] 3.1 Add a bounded deployment job after successful publication, with the full verified-`master` gate, exact SHA/digest handoff, production Environment, non-cancelling serialization and strict host-key checking; extend `tests/test_release_workflow.py` and `tests/test_ci_workflow.py` to reject unsafe gates, secret exposure and incorrect identity or concurrency, then run both test files.
- [ ] 3.2 Report UTC outcome, SHA, digest, publish/build and VPS pull timings, cache status, final HTTPS smoke time and CI-created-to-verified-production seconds only on success; verify success and failure formatting with a disposable SSH target, including an explicit failed result after rollback.
- [ ] 3.3 Update the runbook with Environment configuration, automatic release observation and key revocation or manual digest recovery; verify the commands and names against the configured Environment and repository workflow.

## 4. Pre-merge integration gate

- [ ] 4.1 Run the strict OpenSpec validator, Ruff, focused workflow tests and the short disposable deployment gate; record exact commands and pass/fail results below, and verify no untracked secret or private key entered the working tree.
- [ ] 4.2 Exercise the complete candidate workflow against a disposable SSH/deployment target using a valid published SHA/digest and rejected PR, failed-CI, stale-SHA, malformed-digest and connection-failure cases; record that only the valid case invokes the guarded release and that every failure remains visible without claiming production success.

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

## Workflow follow-up

- Archive `ops-011` on its branch only after every tracked task passes; request approval for each commit and merge separately.
- In `ops-012-first-automatic-release`, verify the first successful merged `master` workflow reaches external HTTPS with the same SHA/digest and record the first automatic timing baseline.
- In `ops-013-release-verification`, run repeated-release and extended recovery checks separately.
