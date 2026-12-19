# Tasks

## 1. Confirm a repeat automatic release

- [ ] 1.1 Find the first eligible `master` release after the `ops-012` baseline and record its CI run, publication run, exact SHA/digest, build and registry timings, VPS pull/cache result, smoke completion and end-to-end duration. Verify that CI, publication and deployment refer to the same SHA/digest and that the deployment result is successful; if no eligible run exists, wait for the next authorized normal release.
- [ ] 1.2 Verify the host release record and public HTTPS for that release, using the current running digest when it is still current or the durable host deploy log when a newer release superseded it. Add a comparison with the `ops-012` baseline to `docs/ci-cd/deployment.md` and this file's verification notes. Verify the host identity and smoke evidence agree with the GitHub summary; record any unavailable evidence explicitly.

## 2. Verify recovery away from production

- [ ] 2.1 Preflight the non-production Docker host, required ports and named Compose projects, then run `ops/tests/deploy-check.sh --core`. Record its PASS/FAIL summary and update `manual-008` in `docs/manual-testing-backlog.md` only if the gate passes. Verify the command exits zero with no FAIL lines and that disposable containers are removed.
- [ ] 2.2 Run the full `ops/tests/deploy-check.sh` matrix and record results for safe rerun, pull failure, migration gate, readiness/HTTPS failure, interruption, rollback failure, state reconciliation and retention. Verify the script exits zero with no FAIL lines; if a bounded defect is found, fix it with a focused regression check and rerun the affected gate.
- [ ] 2.3 Run the focused release-trigger and workflow tests on Linux against the disposable test PostgreSQL, including stale SHA, remote/SSH unavailability and failure reporting. Verify the named tests pass; record the exact command and result in this file's verification notes.

## 3. Close operations evidence

- [ ] 3.1 Review the runbook's key rotation, manual digest release and emergency recovery instructions against the observed test results. Correct any gap and verify each command or state transition against the tracked scripts and the disposable results; document limits that could not be exercised.
- [ ] 3.2 Record the final release and recovery result matrix, commands and remaining limits in this file, update `docs/ci-cd/auto-deploy-backlog.md` and any affected `AGENTS.md` release notes, then run `openspec validate ops-013-release-verification --strict`. Verify every checkbox has matching evidence and validation passes.

## Workflow follow-up

- After implementation review and approval, archive the change, mark its `openspec/backlog.md` row `Done`, and propose the archive commit for user approval.
