# Tasks

## 1. Confirm a repeat automatic release

- [x] 1.1 Find the first eligible `master` release after the `ops-012` baseline and record its CI run, publication run, exact SHA/digest, build and registry timings, VPS pull/cache result, smoke completion and end-to-end duration. Verify that CI, publication and deployment refer to the same SHA/digest and that the deployment result is successful; if no eligible run exists, wait for the next authorized normal release.
- [x] 1.2 Verify the host release record and public HTTPS for that release, using the current running digest when it is still current or the durable host deploy log when a newer release superseded it. Add a comparison with the `ops-012` baseline to `docs/ci-cd/deployment.md` and this file's verification notes. Verify the host identity and smoke evidence agree with the GitHub summary; record any unavailable evidence explicitly.

## 2. Verify recovery away from production

- [x] 2.1 Preflight the non-production Docker host, required ports and named Compose projects, then run `ops/tests/deploy-check.sh --core`. Record its PASS/FAIL summary and update `manual-008` in `docs/manual-testing-backlog.md` only if the gate passes. Verify the command exits zero with no FAIL lines and that disposable containers are removed.
- [x] 2.2 Run the full `ops/tests/deploy-check.sh` matrix and record results for safe rerun, pull failure, migration gate, readiness/HTTPS failure, interruption, rollback failure, state reconciliation and retention. Verify the script exits zero with no FAIL lines; if a bounded defect is found, fix it with a focused regression check and rerun the affected gate.
- [x] 2.3 Run the focused release-trigger and workflow tests on Linux against the disposable test PostgreSQL, including stale SHA, remote/SSH unavailability and failure reporting. Verify the named tests pass; record the exact command and result in this file's verification notes.

## 3. Close operations evidence

- [ ] 3.1 Review the runbook's key rotation, manual digest release and emergency recovery instructions against the observed test results. Correct any gap and verify each command or state transition against the tracked scripts and the disposable results; document limits that could not be exercised.
- [ ] 3.2 Record the final release and recovery result matrix, commands and remaining limits in this file, update `docs/ci-cd/auto-deploy-backlog.md` and any affected `AGENTS.md` release notes, then run `openspec validate ops-013-release-verification --strict`. Verify every checkbox has matching evidence and validation passes.

## Verification

### Task 1.1 — second automatic release (2026-12-19 review)

- Public GitHub Actions REST API: [CI run 50377778413](https://github.com/abr-ya/ai-researcher-py/actions/runs/50377778413) was a successful `master` push for full SHA `946ccb08063aae5339c97fcb7880512c098edc70`, created `2026-12-18T20:03:28Z` and completed `20:04:29Z`. [Publish image run 50377956841](https://github.com/abr-ya/ai-researcher-py/actions/runs/50377956841) was a successful `workflow_run` for the same SHA, created `20:04:33Z` and completed `20:05:51Z`. Its `publish` job `155422076961` succeeded `20:04:39–20:05:01Z`; `deploy` job `155422370421` succeeded `20:05:09–20:05:50Z`.
- GitHub job-step timestamps place **Build candidate** at `20:04:41–20:04:55Z` (about **14 s**) and **Publish image** at `20:04:55–20:04:59Z` (about **4 s**). These are API timestamp estimates, not the authenticated run-summary counters. The run summary is not publicly available in this environment.
- Public GHCR manifest lookup for the full SHA tag returned top-level digest `ghcr.io/abr-ya/ai-researcher-py@sha256:08402a7f5450805079551b8f65174b3d602fa723bed76d40eb7078c931460b40`. The VPS deploy log records this exact digest with `result=success`, `pull_seconds=8.6s`, `pull_result=downloaded`, `migration_result=already-at-head` (`0.0s`), `health_seconds=5.8s`, `smoke_seconds=4.5s` and `smoke_finished_utc=2026-12-18T20:05:47Z`. CI creation to that smoke completion is **139 s**. The successful deploy job and host record agree on the release identity and outcome.

### Task 1.2 — host identity and fresh HTTPS check (2026-12-19)

- Read-only SSH inspection: `docker inspect ai-researcher-api-1` returned the second release's exact digest as `.Config.Image`, health `healthy`, OCI revision label `946ccb08063aae5339c97fcb7880512c098edc70` and the expected source repository. `.deploy/release-state.json` had that digest as `current`, the `ops-012` digest as `previous` and `in_progress: null`. The latest `.deploy/deploy-log.jsonl` record matched the GitHub release digest and succeeded at `2026-12-18T20:05:48Z` after smoke finished at `20:05:47Z`.
- Public HTTPS `GET /health` returned `{"status":"ok"}` and `GET /health/ready` returned `{"status":"ready","database":"connected"}`. The full maintenance smoke, `sudo env BASE=https://31.187.73.201.sslip.io /opt/ai-researcher/ops/smoke-test.sh`, exited `0` with **passed=14 failed=0** at `2026-12-19T10:48:57Z`; report: `/opt/ai-researcher/ops/smoke-report-20261219-104857.txt`. The checks included auth, CRUD, redirect, TLS, deployed commit, proxy-log redaction and container health.
- `docs/ci-cd/deployment.md` §8d now compares the second release with the `ops-012` baseline: build about +6 s, registry push about 0 s, VPS pull -1.1 s, health -0.2 s, smoke -0.3 s and CI-created-to-verified-production -6 s. The second build/push counters are only public job-step timestamp estimates because the authenticated run summary was unavailable; the host's structured pull/smoke record and public job result provide the exact remaining evidence.

### Task 2.1 — short disposable release gate (2026-12-19)

- Host `user-SER4` is Linux, Docker 29.1.3 and Compose 2.40.3; Docker context `default` uses the local daemon. No containers or listeners occupied the harness names or ports 8000, 5433 and 55000; `docker0` had IPv4 `172.17.0.1`. The host is separate from the shared production VPS.
- `bash ops/tests/deploy-check.sh --core` exited `0` with `SUMMARY: passed=20 failed=0`. The gate covered same-schema release, failing migration with the old service still running, compatible rollback after readiness failure, and retention of current, previous and unrelated images. A post-run `docker ps` found no `ops009-deploy` containers. `docs/manual-testing-backlog.md` now marks `manual-008` Passed.

### Task 2.2 — extended disposable release matrix (2026-12-19)

- The first `bash ops/tests/deploy-check.sh` run exited `1`: `passed=59 failed=2`. In two readiness-failure cases, the old image was restored but the harness set `DEPLOY_HEALTH_WAIT=3` for both the broken candidate and its healthy rollback. The latter could not finish its Docker health check before the three-attempt bound, so the rollback record said `failed`. The rest of the matrix passed, including an intentional rollback-failure case.
- Updated only those two harness calls to `DEPLOY_HEALTH_WAIT=15`, matching the short core gate's proven bound, and documented why the rollback needs the same wait. `bash -n ops/tests/deploy-check.sh` passed. The full rerun exited `0` with `SUMMARY: passed=61 failed=0`, with no `FAIL` lines. Safe rerun, stale state, failed pull, migration gate, readiness and external HTTPS failures, interruption, successful and failed rollback, and image retention all passed. A post-run `docker ps` found no `ops009-deploy` containers. No production service or database was changed by these injected failures.

### Task 2.3 — Linux release trigger and workflow tests (2026-12-19)

- Started the disposable database with `docker compose -f docker/compose.test.yml up -d --wait`, then ran `env TEST_DATABASE_URL='postgresql+psycopg://research:research@127.0.0.1:5433/research_test' uv run pytest tests/test_release_trigger.py tests/test_release_workflow.py tests/test_ci_workflow.py -q`: **85 passed** (one Starlette/httpx deprecation warning), exit `0`. The selected files cover stale SHA, unreachable remote, fake-SSH success/failure, deployment result reporting and the CI eligibility gate. `docker compose -f docker/compose.test.yml down` removed the test container and network; no production database was used.

## Workflow follow-up

- After implementation review and approval, archive the change, mark its `openspec/backlog.md` row `Done`, and propose the archive commit for user approval.
