# Design

## Context

`ops-023` (archived 2026-12-26) closed the Math Tutor hosted acceptance with three deferred items: production `demo_model_smoke` log verification (blocked by the missing root logging handler, fixed in `77e58ee`, already merged to `master`), the production Neon `main` aggregate over `demo_model_interactions`, and the API digest rollback/restore drill. The demo rollback/restore drill was meanwhile exercised live by archived `ops-022` (2027-01-01). The smoke flag is currently disabled, no smoke call has happened on a fixed image, and the deployed API digest has been `sha256:57154545...ef936e` since 2026-12-29.

Working agreement (2027-01-02): every command that leaves the repository — VPS over SSH, Neon, `docker` on the VPS — is run by the owner, who pastes the redacted result back; repo-local commands (git, openspec CLI, Ruff) are agent-run.

## Goals / Non-Goals

**Goals:**

- Prove the production logging path works end to end (root handler in the running image, application log lines visible in `docker logs`) without any provider call.
- Record the production aggregate counts of `demo_model_interactions` read-only, with no answer text or credentials in the evidence.
- Exercise the guarded API digest rollback and restore once, with the smoke flag disabled, proving interaction rows and observable behavior survive the round trip.

**Non-Goals:**

- No provider/LLM call, no smoke-flag enablement, no limit raise (`ops-024`).
- No re-run of the demo rollback/restore drill — `ops-022` evidence closes it.
- No code, schema, spec or runbook change unless the drill exposes a defect (which would become its own finding).

## Decisions

1. **Owner-run execution with verbatim commands.** `tasks.md` lists each VPS/Neon command exactly as the owner should run it; the owner pastes the output back and only redacted results are recorded. Alternative — agent-run live commands — rejected by the working agreement and by the project's live-authorization gates.
2. **Handler proof via `event=demo_sign_in`, not a smoke call.** `app/api/demo/session.py` logs `event=demo_sign_in username=... outcome=...` on every demo credential attempt, including an invalid username, which yields `401` and involves no provider, quota or tester secret. An owner-run HTTPS sign-in attempt with a deliberately invalid username, followed by `docker logs`, proves the root handler end to end. Alternative — briefly enabling the smoke flag for one real call — rejected: this change stays provider-free. The specific `event=demo_model_smoke` line moves to `docs/manual-testing-backlog.md` for the next smoke enablement (expected `ops-024`).
3. **Deployed-image check before the log proof.** First read the running image's OCI revision label and confirm it is a commit that includes `77e58ee` (verified locally with `git merge-base --is-ancestor`). If the deployed revision predates the fix, the log task pauses until the next automatic release ships it, and only the rest of the change proceeds — the image currently running since 2026-12-29 is expected to include it.
4. **Aggregate SQL is counts-only.** The owner runs one read-only `SELECT` against production Neon `main` returning `tester_username`, `outcome` and `COUNT(*)` plus a total, never touching text columns (answers, prompts). The connection uses the production `DATABASE_URL` in the owner's hands; the evidence records only the counts and the UTC time.
5. **Demo drill closed by reference.** `ops-023` task 5.2 is recorded as satisfied by archived `ops-022`'s live restricted-channel rollback/restore evidence (owner decision 2027-01-02), not re-run.
6. **API rollback drill through the guarded release path.** The owner reads `.deploy/release-state.json` `current`/`previous`, then runs `ops/deploy.sh --rollback-compatible` targeting the `previous` digest with `DEMO_MODEL_SMOKE_ENABLED=false`. The direct compatibility evidence is archived `ops-022`: the exact previous API image digest remained running and healthy on schema `20261226_0001` during the demo rollback/restore. The `ops-023` task 1.2 dev-branch proof is supporting evidence for the older API image on that same additive schema. Verification after each switch: `/health/ready`, Research `401`/`200` with a key, `/demo/manifest.json` and `/demo/login/`, and unchanged aggregate counts. Then the same guarded path restores the current digest and re-verifies. Alternatives — `docker compose` image swap by hand or skipping the drill — rejected: the guarded path is exactly the documented recovery route this change must prove.

## Risks / Trade-offs

- [The rollback drill briefly switches production to the previous image, with the designed short downtime] → Owner-run inside a chosen low-traffic window; `ops/deploy.sh` verifies readiness and smoke after each switch and rolls back a failed release; the restore step is prepared in advance.
- [The `previous` digest may have been pruned by retention] → The first drill step checks the retained image exists (release state plus a local image inspect); if absent it is pulled by digest from GHCR, which the guarded script already measures.
- [An app log line might not appear even with the fix] → The deployed revision is checked first (decision 3); if the line still does not appear, the discrepancy becomes a recorded finding instead of a silently passed check.
- [Production database access carries credential risk] → The owner runs the SQL read-only from their own environment; counts-only output is recorded, and no connection string or key ever enters the change artifacts.

## Migration Plan

None. The change verifies existing deployment behavior; no schema, code or configuration change is planned. The rollback/restore drill itself is the operation under test, and its recovery path is the same guarded script it exercises.
