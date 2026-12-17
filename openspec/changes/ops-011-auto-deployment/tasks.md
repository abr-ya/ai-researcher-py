# Tasks

## 1. Restricted server trigger

- [ ] 1.1 Implement a tracked forced-command entrypoint with strict full-SHA and project-digest parsing, fixed paths and privilege drop; verify automated tests reject extra arguments, shell syntax, forwarding and any non-project operation without invoking the release path.
- [ ] 1.2 Coordinate checkout update with the existing host release lock, require a clean fast-forward to the requested current `master` SHA, and verify in a disposable checkout that stale, unknown and concurrent requests cannot migrate or switch the service while a valid request can proceed.
- [ ] 1.3 Verify the pulled candidate's OCI revision matches the requested SHA before migrations, retaining the existing digest, migration and rollback gates; run focused tests for matching and mismatched revision, then run `ops/tests/deploy-check.sh --core` to confirm the manual route still works.
- [ ] 1.4 Document the fixed wrapper installation, ownership, sudoers rule, forced-key options and manual recovery path in `docs/ci-cd/deployment.md`; verify each documented path and command against the disposable setup.

## 2. Production access setup

- [ ] 2.1 Install the dedicated account, root-owned wrapper and a new SSH key on the VPS without changing host-wide SSH/firewall policy; verify file ownership, account groups, sudo scope and a baseline comparison of `sshd -T` policy.
- [ ] 2.2 Test the key before registering it in GitHub: verify the authorized release handshake and reject an interactive shell, arbitrary command, forwarding, invalid digest and stale SHA; confirm the running digest and database revision remain unchanged after rejection and record redacted results in this file.
- [ ] 2.3 Verify the server SSH host key over the existing trusted operator connection, then configure the `production` GitHub Environment with the dedicated private key, verified `known_hosts`, host/user metadata and `master` deployment branch restriction; confirm only the deployment job can reference the key and no key material appears in repository files or logs.

## 3. Release workflow and reporting

- [ ] 3.1 Add a bounded deployment job after successful publication, with the full verified-`master` gate, exact SHA/digest handoff, production Environment, non-cancelling serialization and strict host-key checking; extend `tests/test_release_workflow.py` and `tests/test_ci_workflow.py` to reject unsafe gates, secret exposure and incorrect identity or concurrency, then run both test files.
- [ ] 3.2 Report UTC outcome, SHA, digest, publish/build and VPS pull timings, cache status, final HTTPS smoke time and CI-created-to-verified-production seconds only on success; verify success and failure formatting with a disposable SSH target, including an explicit failed result after rollback.
- [ ] 3.3 Update the runbook with Environment configuration, automatic release observation and key revocation or manual digest recovery; verify the commands and names against the configured Environment and repository workflow.

## 4. Pre-merge integration gate

- [ ] 4.1 Run the strict OpenSpec validator, Ruff, focused workflow tests and the short disposable deployment gate; record exact commands and pass/fail results below, and verify no untracked secret or private key entered the working tree.
- [ ] 4.2 Exercise the complete candidate workflow against a disposable SSH/deployment target using a valid published SHA/digest and rejected PR, failed-CI, stale-SHA, malformed-digest and connection-failure cases; record that only the valid case invokes the guarded release and that every failure remains visible without claiming production success.

## Verification record

Fill in commands, UTC time and results while implementing. No task above is complete on the basis of this plan alone.

## Workflow follow-up

- Archive `ops-011` on its branch only after every tracked task passes; request approval for each commit and merge separately.
- In `ops-012-first-automatic-release`, verify the first successful merged `master` workflow reaches external HTTPS with the same SHA/digest and record the first automatic timing baseline.
- In `ops-013-release-verification`, run repeated-release and extended recovery checks separately.
