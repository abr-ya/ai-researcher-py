# Tasks

## 1. Verify the first automatic release

- [ ] 1.1 Record the GitHub-side frame of the release: from the public API or the Actions page,
      confirm that CI run `50372380498` (push, `c5ed814`, success), publish run `50372563826` and
      its `deploy` job (success, 19:34:03–19:34:48 UTC on 2026-12-18) form one chain, and save the
      stage timestamps in the change's verification notes. Verification: the recorded chain names
      the same head SHA for all three stages and totals ≈147 s from CI `created_at`
      (19:32:21Z) to deploy completion (19:34:48Z).
- [ ] 1.2 The operator opens the authenticated run summary of run `50372563826`
      (https://github.com/abr-ya/ai-researcher-py/actions/runs/50372563826) and copies the
      deployment report values: exact digest, build seconds, registry push seconds, VPS pull
      seconds and cache status, smoke seconds and `smoke_finished_utc`, and the
      CI-created-to-verified-production duration. Verification: the copied values include a
      `sha256:` digest bound to `c5ed814` and a success result with a smoke completion time.
- [ ] 1.3 Confirm production runs the released digest: on the VPS, compare the running image
      identity of the compose service with the digest recorded in 1.2, and run the release
      smoke check (`sudo env BASE=https://31.187.73.201.sslip.io ops/smoke-test.sh`).
      Verification: the running image matches the recorded digest and the smoke exits `0`.

## 2. Confirm the exclusions

- [ ] 2.1 Re-run the contract tests that keep ineligible runs from deploying:
      `uv run pytest tests/test_release_workflow.py tests/test_release_trigger.py tests/test_ci_workflow.py`
      (after `uv sync`, with the test PostgreSQL up per AGENTS.md §8). Verification: the run
      passes and includes the assertions that pull-request and failed-CI runs neither receive
      the deployment credential nor start deployment.
- [ ] 2.2 Collect the live exclusion evidence: confirm that PR #20's pull-request CI run
      produced no `Publish image` run and that every `Publish image` run on `master` follows a
      `push`-triggered successful CI run; note that no failed `master` CI run exists to observe
      and that the contract tests of 2.1 cover that case mechanically. Verification: the noted
      evidence states the run list source and date.

## 3. Record the baseline and close the documentation

- [ ] 3.1 Write the first automatic release baseline into `docs/ci-cd/deployment.md` §8d:
      SHA, digest, UTC timestamps, build/push/pull/smoke seconds, pull cache status, and the
      CI-created-to-verified-production duration, following the timing convention of
      `docs/ci-cd/auto-deploy-backlog.md` and the manual-release precedent of §8b.
      Verification: the recorded values match the notes from 1.1–1.3 and the section states
      that the automatic path is now the normal release route.
- [ ] 3.2 Add the verification section to this change: commands run, evidence collected and
      results, including the live service check of 1.3. Verification: the section lists each
      check with its outcome and no task stays unchecked without its named verification
      having actually run.

## Workflow follow-up

- Validate the change (`openspec validate "ops-012-first-automatic-release" --strict`) and
  confirm `progress.remaining: 0` before archiving.
- Archive the change, set the `ops-012-first-automatic-release` backlog row to `Done` in the
  same commit, and propose the archive commit for approval.
- Leave `ops-013-release-verification` as the next queued row; repeated-release comparison
  uses the baseline recorded here.
