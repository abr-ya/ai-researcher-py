# Design

## Context

The demo Math gateway already exists in `app/api/demo/math_tutor.py` with shared mappings in `app/api/math_tutor_common.py` and the bounded in-memory store in `app/services/math_tutor_sessions.py`. The existing focused suite has four demo API checks plus one migrated-PostgreSQL sign-in/read check. `ops-026` expands those checks to the full negative and concurrency matrix deferred by `feature-032` before hosted release `feature-033`.

## Goals / Non-Goals

**Goals:** Prove the existing `math-tutor-demo-access` behavior across isolation, authentication/audience boundaries, tester lifecycle, Origin/body validation, quotas, expiry, privacy and concurrency. Keep the matrix deterministic, offline, disposable-database only and easy to rerun as a release gate.

**Non-Goals:** New routes or error statuses, changes to session semantics, browser UI, model/provider behavior, production/VPS/Neon access, hosted enablement, `feature-033` acceptance or `ops-022`/`ops-025` work.

## Decisions

1. **One focused QA module with two fixture levels.** Add a dedicated pytest module for the expanded matrix. Use a TestClient with dependency overrides and two deterministic tester records for fast request-level cases, and the existing migrated disposable-PostgreSQL fixture plus real sign-in cookie path for tester-row lifecycle cases. Avoid duplicating the session store in the tests.
2. **Control time explicitly.** For expiry and slot-recovery cases, inject a deterministic clock into `MathTutorSessions` and set/test tester row timestamps explicitly. This proves idle/absolute expiry, tester expiry and slot release without sleeps or wall-clock flakiness.
3. **Test each security boundary through the route when possible.** Exercise missing/wrong `X-Math-Session-Token`, missing/wrong API key, missing/invalid cookie, foreign owner, direct/demo audience mismatch, disabled flag and Origin failures through `/api/demo/v1/math-tutor/*`; assert the published safe body, no-store header and that no session/revision changes occur.
4. **Lifecycle matrix uses the real tester row where identity matters.** Verify active, suspended, revoked and expired testers across create/read/message, including the fixed `200` suspended notice with no mutation and restored access after reactivation where permitted. Revocation and expiry remain refusals with no product action.
5. **Limits and races use both store and route checks.** Verify per-tester three-session cap, 40-message limit, question-rate refusal, global capacity and slot recovery. Use bounded threads/barriers for concurrent creation and same-revision mutation attempts; assert atomic counts, one accepted transition and no lost update. Keep direct-session behavior unchanged.
6. **No paid model path in QA.** Question cases run with the provider disabled or a scripted fake, asserting safe fallback/degraded behavior and zero provider access; deterministic step/hint flows must work without any model.
7. **Defect discipline.** A failing assertion is not relaxed to pass. Record the defect in this change's verification notes and fix it separately if it requires behavior/spec change, then rerun the whole focused matrix plus Ruff and strict OpenSpec validation. Evidence contains only commands, counts, statuses and dates.
8. **No production work.** All checks use disposable local PostgreSQL or in-process TestClient/store state; no Neon, VPS, browser release, real credentials or provider calls belong here.

## Risks / Trade-offs

- **Over-mocked TestClient hides the real cookie/tester path** → keep the migrated-database cookie lifecycle test and use route-level checks for boundary assertions.
- **Concurrency tests become flaky** → use small thread counts, explicit barriers/timeouts and assertions on invariants (maximum admitted count, single revision) rather than thread ordering.
- **In-memory store lifetime differs from production topology** → test the accepted one-worker/one-replica behavior; shared-store support remains a separate change.
- **QA discovers a contract violation close to release** → keep the gate open, document the failure, fix in a separate focused change/fix, and rerun the full matrix before closing `ops-026`.

## Migration Plan

1. Add the focused QA module/fixtures and run the existing focused checks.
2. Implement the isolation/access/lifecycle, Origin/body/privacy and limits/concurrency matrices.
3. Run the focused suite against disposable PostgreSQL, Ruff and strict OpenSpec validation; record redacted evidence and any separate defect fixes.
4. Update progress references and archive after all tasks and evidence pass. No schema or environment migration is required.
