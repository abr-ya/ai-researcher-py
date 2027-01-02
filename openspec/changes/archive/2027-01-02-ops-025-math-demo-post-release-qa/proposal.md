# Proposal

## Why

Math Tutor hosted acceptance passed in `ops-023` (2026-12-26), but three verification pieces were deferred to this change: the production `demo_model_smoke` log inspection could not run because the application configured no root logging handler (the fix `77e58ee` was committed and deploys with the next automatic release), the read-only production Neon `main` aggregate over `demo_model_interactions` was not run, and the API digest rollback/restore drill was not exercised. These are the remaining QA prerequisites before `feature-038` can close Math Tutor MVP 0.1 (`MATH-010`).

## What Changes

- Verify with owner-run VPS checks that the deployed API image includes the logging-handler fix `77e58ee` and that application log lines now reach `docker logs` (handler proof). The `event=demo_model_smoke` line appears only on a real smoke call and the smoke flag is off, so capture of that specific line is tracked for the next smoke enablement (expected with `ops-024`) in `docs/manual-testing-backlog.md`; no provider call is made here.
- Run the read-only aggregate SQL against production Neon `main` over `demo_model_interactions` — counts by tester and outcome only, never answer text, keys or cookies.
- Exercise the guarded API digest rollback/restore drill with the smoke flag disabled through `ops/deploy.sh --rollback-compatible`, using the archived `ops-022` production evidence that the retained previous API digest served on schema `20261226_0001` during the demo rollback/restore, then restore the current digest; verify health, Research/demo behavior and unchanged interaction-row counts across the drill.
- Close the remaining `ops-023` deferred item by reference: the demo rollback/restore drill (`ops-023` task 5.2) is already covered by archived `ops-022`'s 2027-01-01 live restricted-channel evidence, so it is recorded as satisfied instead of re-run (owner decision 2027-01-02).
- Record redacted evidence (SHAs, digests, revisions, UTC times, commands and results) in this change's `tasks.md`, and update the Math Tutor product docs and backlog row.

Out of scope: provider or LLM calls, enabling the demo smoke flag, raising smoke limits (`ops-024`), demo publication or demo rollback drills (covered by `ops-022`), database schema changes, application code changes, extended selective-release failure drills (`ops-028`), and the Math Tutor hosted release itself (`feature-038`).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. This change records verification evidence for behavior already specified and implemented; it does not change system requirements. The change declares `skip_specs: true`.

## Impact

Affected layers: `deploy`, `docs`. The change uses the existing VPS deployment tooling (`ops/deploy.sh`, `.deploy/` release state), the production Neon `main` database (read-only SQL), `docker logs`, and the Math Tutor product documentation. Every VPS/Neon command is owner-run: the change records the exact command and the owner pastes the redacted result (working agreement, 2027-01-02). No application code, API contract, database schema, or provider behavior changes are planned.
