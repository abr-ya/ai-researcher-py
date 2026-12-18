# Tasks

## 1. Verify the first automatic release

- [x] 1.1 Record the GitHub-side frame of the release: from the public API or the Actions page,
      confirm that CI run `50372380498` (push, `c5ed814`, success), publish run `50372563826` and
      its `deploy` job (success, 19:34:03–19:34:48 UTC on 2026-12-18) form one chain, and save the
      stage timestamps in the change's verification notes. Verification: the recorded chain names
      the same head SHA for all three stages and totals ≈147 s from CI `created_at`
      (19:32:21Z) to deploy completion (19:34:48Z).
- [x] 1.2 The operator opens the authenticated run summary of run `50372563826`
      (https://github.com/abr-ya/ai-researcher-py/actions/runs/50372563826) and copies the
      deployment report values: exact digest, build seconds, registry push seconds, VPS pull
      seconds and cache status, smoke seconds and `smoke_finished_utc`, and the
      CI-created-to-verified-production duration. Verification: the copied values include a
      `sha256:` digest bound to `c5ed814` and a success result with a smoke completion time.
- [x] 1.3 Confirm production runs the released digest: on the VPS, compare the running image
      identity of the compose service with the digest recorded in 1.2, and run the release
      smoke check (`sudo env BASE=https://31.187.73.201.sslip.io ops/smoke-test.sh`).
      Verification: the running image matches the recorded digest and the smoke exits `0`.

## 2. Confirm the exclusions

- [x] 2.1 Re-run the contract tests that keep ineligible runs from deploying:
      `uv run pytest tests/test_release_workflow.py tests/test_release_trigger.py tests/test_ci_workflow.py`
      (after `uv sync`, with the test PostgreSQL up per AGENTS.md §8). Verification: the run
      passes and includes the assertions that pull-request and failed-CI runs neither receive
      the deployment credential nor start deployment.
- [x] 2.2 Collect the live exclusion evidence: confirm that PR #20's pull-request CI run
      produced no `Publish image` run and that every `Publish image` run on `master` follows a
      `push`-triggered successful CI run; note that no failed `master` CI run exists to observe
      and that the contract tests of 2.1 cover that case mechanically. Verification: the noted
      evidence states the run list source and date.

## 3. Record the baseline and close the documentation

- [x] 3.1 Write the first automatic release baseline into `docs/ci-cd/deployment.md` §8d:
      SHA, digest, UTC timestamps, build/push/pull/smoke seconds, pull cache status, and the
      CI-created-to-verified-production duration, following the timing convention of
      `docs/ci-cd/auto-deploy-backlog.md` and the manual-release precedent of §8b.
      Verification: the recorded values match the notes from 1.1–1.3 and the section states
      that the automatic path is now the normal release route.
- [x] 3.2 Add the verification section to this change: commands run, evidence collected and
      results, including the live service check of 1.3. Verification: the section lists each
      check with its outcome and no task stays unchecked without its named verification
      having actually run.

## Verification

### Task 1.1 — GitHub-side release chain (source: GitHub REST API, unauthenticated, 2026-12-18)

One chain, one head SHA `c5ed814a3588a0a7d80e8dbdcd8a1c750babc415` (merge of PR #20, `master`):

| Stage | Run / job | Event | Result | Started (UTC) | Finished (UTC) |
|---|---|---|---|---|---|
| CI | run `50372380498` | push | success | 2026-12-18T19:32:21Z | 2026-12-18T19:33:20Z (59 s) |
| Publish image | run `50372563826`, `publish` job `155403018506` | workflow_run | success | 19:33:35Z | 19:33:55Z (20 s) |
| Deploy | `deploy` job `155403365010` | (same run) | success | 19:34:03Z | 19:34:48Z (45 s) |

CI `created_at` 19:32:21Z → deploy completion 19:34:48Z = **147 s** CI-created-to-deploy-finish
(the exact CI-created-to-verified-production value comes from the run summary in 1.2, which uses
the smoke completion time).

### Task 1.2 — run summary values (source: authenticated GitHub run summary of run `50372563826`, copied by the operator 2026-12-18)

- Digest: `ghcr.io/abr-ya/ai-researcher-py@sha256:a9e816e75891b21517a94d9844b698e9baebdebbc45f55379740a76305dcba27`,
  commit `c5ed814a3588a0a7d80e8dbdcd8a1c750babc415` — a `sha256:` digest bound to the verified SHA.
- Build: 8 s, 0 cached steps (runner-local); uncompressed image 70,853,256 bytes; registry push: 4 s.
- Deploy: started 19:34:04Z, finished 19:34:47Z; VPS pull 9.7 s (`downloaded`, not cached);
  migration `already-at-head` (0.0 s); readiness and container health 6.0 s;
  external HTTPS smoke 4.8 s, smoke finished `2026-12-18T19:34:46Z`.
- Result: `success`; **CI-created-to-verified-production: 145 s** (CI created 19:32:21Z → smoke
  19:34:46Z), consistent with the ≈147 s job-level frame of 1.1 (job timestamps include
  post-smoke finalization).
- The publication summary block of the same run agrees: the `publish` job ran
  19:33:37–19:33:54Z (16 s elapsed), build 8 s, registry push 4 s, uncompressed image
  70,853,256 bytes, result `published`, the same digest.

### Task 1.3 — live production check (operator on the VPS, 2026-12-18)

- `docker inspect ai-researcher-api-1 --format '{{.Config.Image}}'` returned
  `ghcr.io/abr-ya/ai-researcher-py@sha256:a9e816e75891b21517a94d9844b698e9baebdebbc45f55379740a76305dcba27`
  — exactly the digest recorded in 1.2; the running container is the released image.
- Release smoke `sudo env BASE=https://31.187.73.201.sslip.io
  /opt/ai-researcher/ops/smoke-test.sh` at `2026-12-18T19:55:01Z`:
  **passed=14 failed=0** (exit `0`), report
  `/opt/ai-researcher/ops/smoke-report-20261218-195501.txt`. Among the passing checks:
  liveness/readiness `200`, the full API-key CRUD round trip, the HTTPS redirect, the Let's
  Encrypt certificate (valid to 2027-03-13), **"the deployed commit is origin/master —
  `c5ed814a`"**, no key in the proxy log, a healthy container and a scheduled certbot timer.
- A first smoke attempt with the relative path `ops/smoke-test.sh` from `$HOME` failed with
  `env: 'ops/smoke-test.sh': No such file or directory` — a working-directory issue only; the
  rerun with the absolute path passed as above.

### Tasks 3.1–3.2 — documentation closure

- The baseline table and the normal-route statement are in `docs/ci-cd/deployment.md` §8d
  ("First automatic release and timing baseline (2026-12-18, `ops-012`)"), with the
  post-release live check noted there as well.
- This verification section is the durable record of the change: every task above carries its
  own outcome, and all seven tasks are checked only after their named verification ran.

### Task 2.1 — contract tests (run 2026-12-18, this Windows workstation + Linux CI)

- Local focused run, `uv run pytest --noconftest tests/test_release_workflow.py
  tests/test_release_trigger.py tests/test_ci_workflow.py -q`:
  **78 passed, 2 skipped, 5 failed**. The 5 failures are all in
  `tests/test_release_trigger.py` host-side script tests and are environmental:
  `flock: command not found` in Git Bash on Windows (same known limitation as the
  `ops-011` local runs, which excluded that file; the skipped 2 are the Linux-only
  fake-SSH tests). No workflow-contract assertion failed.
- The exclusion assertions the task names all passed locally:
  `test_release_is_gated_on_the_exact_successful_master_push`,
  `test_gate_rejects_unsafe_conditions`,
  `test_deploy_job_is_gated_and_serialized_in_the_production_environment`,
  `test_deploy_contract_rejects_unsafe_environment_concurrency_or_secret_exposure`,
  `test_ci_workflow.py::test_release_workflows_only_follow_completed_ci_runs`,
  `test_every_release_job_gates_on_the_verified_master_push`.
- The full suite, including the `flock`-dependent trigger tests, passed on Linux with
  the test PostgreSQL in **CI run `50372380498` (push, `c5ed814`, success)** — the
  same SHA this change verifies — so the authoritative pass for the released commit is
  green on Linux; the local run is the repeat of the contract half.

### Task 2.2 — live exclusion evidence (source: GitHub REST API, unauthenticated, 2026-12-18)

- Branch `ops-011-auto-deployment` (PR #20) has three CI runs, all `pull_request` event:
  `50147606544` (`d980d96`, **failure**), `50148134992` (`3833c3a`, success),
  `50149790722` (`e58a6d8`, success). **No `Publish image` run exists on that branch** — a PR
  run, including a failed CI run, published and deployed nothing.
- On `master`, every `Publish image` run in the listing (runs `49741073141`, `49906955102`,
  `49990275846`, `50372563826`) is `workflow_run`-triggered and follows a `push`-triggered
  successful CI run on the same SHA. No failed `master` CI run exists to observe; the failed
  PR-branch CI run above plus the contract tests of 2.1 cover the failed-run case.

## Workflow follow-up

- Validate the change (`openspec validate "ops-012-first-automatic-release" --strict`) and
  confirm `progress.remaining: 0` before archiving.
- Archive the change, set the `ops-012-first-automatic-release` backlog row to `Done` in the
  same commit, and propose the archive commit for approval.
- Leave `ops-013-release-verification` as the next queued row; repeated-release comparison
  uses the baseline recorded here.
