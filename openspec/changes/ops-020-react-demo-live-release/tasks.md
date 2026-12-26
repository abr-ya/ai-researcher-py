# Tasks

## 1. Baseline and release inputs

- [ ] 1.1 Record the live checkout SHA, API image digest, Alembic revision, `/health/ready`, current demo pointer if present, and API deploy trigger checksum in a redacted verification log; verify the checkout is clean, the migration is at the expected head, and the selected demo SHA has successful push-event CI on `master`.
- [ ] 1.2 Inspect the dedicated React account, forced-command key, host-key fingerprint, installed helper/trigger/publisher paths and current GitHub `react-production` Environment metadata without printing secrets; record the exact missing or stale pieces and verify the API deploy key/account remains separate.

## 2. Live host activation

- [ ] 2.1 Install the reviewed `ops-018` trigger, renamed artifact helper and publisher as root-owned copies from the released `master` checkout; verify owner/mode/checksum, test that malformed publish requests are refused and a missing stage cannot switch `current`, and compare the API deploy trigger checksum with the baseline.
- [ ] 2.2 Activate the host-only gateway snippet, tracked Nginx site and demo session secret in the runbook's dependency order; use `nginx -t` before reload and the guarded API release path for any required container recreation, then verify `/health/ready`, HTTPS login behavior, `/api/demo/` rejection without a session and that no secret appears in recorded output.
- [ ] 2.3 Verify the tester migration and provision the minimum temporary tester access needed for the hosted check; confirm sign-in/session probe and revocation or suspension behavior over HTTPS, recording only tester identifiers and redacted results. Correct any runbook command that fails and rerun it.

## 3. Dedicated GitHub release channel

- [ ] 3.1 Configure `react-production` with the dedicated SSH key and verified known-host entry, documented host variables and `master` branch restriction; verify the Environment metadata and a connection through the dedicated key without recording the private key, and confirm the API `production` Environment is unchanged.
- [ ] 3.2 Run the documented invalid-command checks through the dedicated forced-command channel; verify arbitrary text, malformed `publish` requests and an absent staged archive are refused without switching the live demo or affecting the API deployment channel.

## 4. Release, rollback and evidence

- [ ] 4.1 Ensure two distinct eligible demo versions are available for the rollback drill, publishing an older green `master` baseline first if needed; verify both version directories and the prior `current` target before the target release.
- [ ] 4.2 Run **React release** for an exact green `master` target SHA; verify the workflow's package, provenance, delivery, publication and HTTPS stages all succeed, requested and served SHAs match, referenced assets resolve, and the run summary records UTC stage timings.
- [ ] 4.3 Roll back to the distinct prior version with the documented command, verify its served manifest over HTTPS, then restore the target and verify its served SHA; compare the API image digest, Alembic revision and `/health/ready` with the post-activation baseline to prove the demo-only release and rollback left them untouched.
- [ ] 4.4 Record redacted live commands/results, SHA identities, workflow run links or IDs, UTC timings, rollback evidence and any runbook corrections in this file; verify no secrets or tester keys are present and `openspec validate ops-020-react-demo-live-release --strict` passes.

## Workflow follow-up

- Archive this change only after all live evidence above is complete and verified. Then restore the parked `ops-019-selective-demo-release` plan as the sole active OpenSpec change and update the backlog under the repository's commit-approval workflow.

## Verification

Pending live execution. Record exact commands, UTC time and redacted results here during apply.
