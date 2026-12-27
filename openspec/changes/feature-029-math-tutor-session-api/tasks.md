# Tasks

## 1. Bounded session core (MATH-004)

- [ ] 1.1 Add `MATH_TUTOR_ENABLED=false` to settings and `.env.example`, initialize one application-owned session store, and verify flag-off routes return 404 while existing routes still start in focused config/app checks.
- [ ] 1.2 Implement generated-exercise session creation with private token digest, audience/owner binding, 100-record capacity, 60-minute idle/two-hour absolute expiry, and one-time token return; verify isolated unit cases for entropy, hash-only storage, wrong token/audience/owner, expiry, capacity, and restart loss.
- [ ] 1.3 Implement revisioned per-session transitions with 40-turn budget and solved terminal state; verify focused concurrent/stale/expired/limit cases preserve state and increment exactly once only for processed messages.

## 2. Deterministic tutoring without a model (MATH-004)

- [ ] 2.1 Connect the existing exact engine to session step messages and reviewed Russian feedback; verify wrong, unsupported, repeated, alternate-equivalent, accepted and solved cases preserve or replace the current equation exactly as specified.
- [ ] 2.2 Add two ordered, non-solving hints and the explicit fixed `fallback` for free questions; verify hint cap/reset, question turn consumption, no provider call, no stored/echoed question, and no root or computed next equality in feedback.

## 3. Direct REST API (MATH-005)

- [ ] 3.1 Add strict create/read/message schemas and API-key-protected `/api/v1/math-tutor/sessions` routes with the published 201/200 shapes, one-time token, no-store headers, and 404/409/422/429/503 mappings; verify focused TestClient and OpenAPI cases, including unknown fields and errors without input echo.
- [ ] 3.2 Run the direct create → wrong step → hint → accepted alternative → read → solved → terminal flow with LLM disabled; verify Research, Movie, health and demo contracts remain unaffected in targeted checks, then document the executable API smoke and exact results in this change's verification notes and product progress log.

## Workflow follow-up

- After verified implementation and approved stage commits, sync specs, archive this change, and mark its OpenSpec backlog row Done. Start `feature-032` gateway, then `feature-031` client for the first protected browser pilot; add real model questions in `feature-030` and final hosted acceptance in `feature-033`.
