# Tasks

## 1. Bounded session core (MATH-004)

- [x] 1.1 Add `MATH_TUTOR_ENABLED=false` to settings and `.env.example`, initialize one application-owned session store, and verify flag-off routes return 404 while existing routes still start in focused config/app checks.
- [x] 1.2 Implement generated-exercise session creation with private token digest, audience/owner binding, 100-record capacity, 60-minute idle/two-hour absolute expiry, and one-time token return; verify isolated unit cases for entropy, hash-only storage, wrong token/audience/owner, expiry, capacity, and restart loss.
- [x] 1.3 Implement revisioned per-session transitions with 40-turn budget and solved terminal state; verify focused concurrent/stale/expired/limit cases preserve state and increment exactly once only for processed messages.

## 2. Deterministic tutoring without a model (MATH-004)

- [x] 2.1 Connect the existing exact engine to session step messages and reviewed Russian feedback; verify wrong, unsupported, repeated, alternate-equivalent, accepted and solved cases preserve or replace the current equation exactly as specified.
- [x] 2.2 Add two ordered, non-solving hints and the explicit fixed `fallback` for free questions; verify hint cap/reset, question turn consumption, no provider call, no stored/echoed question, and no root or computed next equality in feedback.

## 3. Direct REST API (MATH-005)

- [x] 3.1 Add strict create/read/message schemas and API-key-protected `/api/v1/math-tutor/sessions` routes with the published 201/200 shapes, one-time token, no-store headers, and 404/409/422/429/503 mappings; verify focused TestClient and OpenAPI cases, including unknown fields and errors without input echo.
- [x] 3.2 Run the direct create → wrong step → hint → accepted alternative → read → solved → terminal flow with LLM disabled; verify Research, Movie, health and demo contracts remain unaffected in targeted checks, then document the executable API smoke and exact results in this change's verification notes and product progress log.

## Workflow follow-up

- After verified implementation and approved stage commits, sync specs, archive this change, and mark its OpenSpec backlog row Done. Start `feature-032` gateway, then `feature-031` client for the first protected browser pilot; add real model questions in `feature-030` and final hosted acceptance in `feature-033`.

## Verification (2026-12-27)

- `uv run ruff check .` — passed.
- `uv run python -m unittest discover -s tests -p test_math_tutor_sessions.py -q` — 7 passed, fully offline. This is the repeatable direct API smoke: `MathTutorApiTests.test_direct_full_flow_errors_and_openapi` uses a fixed generated exercise and a TestClient with a fake API key and `LLM_ENABLED=false`. It covers 201 create, 404 without Math token, wrong step, hint, alternate accepted step, GET snapshot, fixed question fallback, solved terminal 409, strict 422 and the OpenAPI paths. Other tests cover token/owner/audience isolation, restart and expiry, 100-session capacity, 40-turn budget, concurrent revision conflict, hint cap/reset, 429/503 and no-store errors.
- `uv run python -m unittest discover -s tests -p test_math_tutor_engine.py -q` — 14 passed, fully offline.
- Targeted existing-route smoke in the new TestClient test: `/health` stayed 200; unauthenticated Research, Movie and demo routes stayed 401; disabled Math Tutor returned 404. No database or provider request was made. This is a focused mount/auth regression check, not full integration coverage.
- `openspec validate feature-029-math-tutor-session-api --strict` — passed. Full PostgreSQL pytest, live provider, browser and VPS checks were not run for this backend-only change.
