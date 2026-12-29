# Tasks

## 1. Baseline and focused harness

- [x] 1.1 Record the base SHA, active OpenSpec slot, existing demo gateway tests and `math-tutor-demo-access` requirements; confirm the focused suite and disposable local PostgreSQL baseline work without provider, Neon or VPS access.
- [x] 1.2 Add focused QA fixtures for two deterministic testers, signed cookies, exact configured Origin, isolated session store/clock and migrated-database tester rows; verify the existing happy-path create/read/step/hint/question fallback remains unchanged.

## 2. Access, isolation and lifecycle matrix

- [x] 2.1 Verify two-tester read/write isolation across create/read/message; missing and wrong `X-Math-Session-Token`; direct/demo audience mismatch; missing/wrong API key and tester cookie. Assert the same safe 404 for unauthorized session access and no session or revision mutation.
- [x] 2.2 Verify active, suspended, revoked, expired and reactivated tester behavior across create/read/message using the real migrated tester row/cookie path where identity matters; suspension returns the fixed `200` notice with unchanged revision/budget, reactivation restores permitted access, and disabled `MATH_TUTOR_ENABLED` returns the fixed 404.
- [x] 2.3 Verify the exact Origin matrix on create/message (missing, blank, foreign, configured hosted/local development values) and that GET does not require Origin; verify strict bodies, unknown/extra fields, oversized or malformed step/question payloads, invalid type/revision combinations and the published 400/401/404/409/422/429/503 mappings.

## 3. Limits, privacy and concurrency

- [x] 3.1 Verify the per-tester three-session cap, 40-message limit, question-rate limit, global capacity and expiry slot recovery with a deterministic clock; confirm direct sessions retain their existing admission path and limits.
- [x] 3.2 Verify bounded concurrent same-tester creation never exceeds three sessions, concurrent global admissions respect capacity, and same-revision/in-flight question races allow at most one mutation/revision transition without double updates; confirm question fallback with LLM disabled makes no provider call.
- [x] 3.3 Verify `Cache-Control: no-store` on every success, suspended notice and error, and that responses/logs do not expose the upstream key, Math session token after creation, token hash, private root, raw question/provider text, secrets or another tester's data.

## 4. Verification and close-out

- [x] 4.1 Run the focused QA module and existing demo/session/question checks against disposable local PostgreSQL, Ruff and strict OpenSpec validation; record commands, counts, dated redacted evidence and any defects. Fix defects separately without weakening assertions, then rerun the matrix; no provider, Neon or VPS access.
- [x] 4.2 Update Math Tutor progress/backlog references, confirm `feature-033` remains the next hosted-release change after `ops-022`/`ops-025` follow-ups, and archive `ops-026` with all tasks and evidence complete.

## Verification

2026-12-29, stage 1 (tasks 1.1–1.2):

- Base SHA `732943f` on branch `ops-026-math-tutor-demo-gateway-qa`; active OpenSpec slot is `ops-026` only after archived `ops-027`. Read `openspec/specs/math-tutor-demo-access/spec.md` and the focused `tests/test_math_tutor_demo_api.py`, `tests/test_math_tutor_sessions.py` and `tests/test_math_tutor_question_api.py` baseline.
- Disposable local PostgreSQL was started from `docker/compose.test.yml` on `127.0.0.1:5433`; baseline command `TEST_DATABASE_URL='postgresql+psycopg://research:research@127.0.0.1:5433/research_test' uv run --offline pytest tests/test_math_tutor_demo_api.py tests/test_math_tutor_sessions.py tests/test_math_tutor_question_api.py -q` — `22 passed`; focused Ruff passed. No provider, Neon or VPS access.
- Added `tests/test_math_tutor_demo_gateway_qa.py` with deterministic fake clock/testers, signed-cookie and exact-Origin helpers, isolated `MathTutorSessions` store and migrated PostgreSQL tester-row factory. Tests confirm the existing create/read/step/hint/question fallback path, no-store headers and two distinct tester identities remain unchanged; `llm_enabled=False` and `_env_file=None` keep the question fallback offline.
- Combined focused command with the new module: `24 passed`; focused Ruff for the new module passed. No persistent session data or secrets are asserted in evidence.

2026-12-29, stage 2 (tasks 2.1–2.3):

- Added route-level isolation/authentication cases for two early platform user accounts (`alice`, `bob`): foreign-owner read/message, wrong/missing Math session token, direct/demo audience mismatch, missing/wrong API key across all three operations, missing/invalid cookie, same fixed 404 envelope and no revision/session change.
- Added real-migrated-PostgreSQL account lifecycle cases: active create/read/message, suspension across all operations returns the fixed `200` notice without changing revision/message budget, reactivation restores access, revocation and expiry return `401 Invalid or missing demo session`, and disabled `MATH_TUTOR_ENABLED` returns fixed `404` for all three operations.
- Added exact Origin matrix: missing/blank/foreign/trailing-slash/case-variant rejected `400` without mutation on create/message, GET works without Origin, explicit local-development loopback origin works only when configured. Added strict-body/malformed/oversized/unknown-field/invalid-revision cases and published `400/401/404/409/422/429/503` mappings, including quota `429` and capacity `503`; responses retain `Cache-Control: no-store`.
- Added the user-account terminology/data-preservation note to `docs/capabilities/math-tutor/mvp-0.1.md` and `docs/ci-cd/deployment.md`: demo tester accounts are the platform's first user accounts and their IDs/records are retained for a future durable user model; only disposable local QA databases are discarded.
- Focused QA module: `7 passed`; combined focused suite with existing demo/session/question checks: `29 passed`; Ruff passed. Local disposable PostgreSQL only; no provider, Neon or VPS access.

2026-12-29, stage 3 (tasks 3.1–3.3):

- Added deterministic-clock limit cases: per-tester three-session cap, direct sessions retaining their separate admission path, expiry slot recovery, 40-message limit with `429 Session message limit reached`, per-tester question rate `429 Question rate limit reached` without turn/provider call, global question-rate refusal, and bounded global capacity.
- Added concurrency cases with 12-thread barriers: concurrent demo creation admits exactly 3 sessions for one tester, concurrent global admissions respect a patched capacity of 5, and an in-flight demo question reservation rejects concurrent hint/question attempts with `SessionConflict` and commits one revision/provider call. Disabled-LLM question fallback confirms zero provider calls.
- Added privacy checks: success/read/question fallback and error/suspended notices carry `Cache-Control: no-store`; responses after creation omit token, API key, secret, private question marker, provider text and root key; application logs omit marker, token, key, secret and provider output.
- Focused QA module: `13 passed`; combined focused suite: `35 passed`; Ruff passed. Only scripted fake providers were used; no real provider, Neon or VPS access.

2026-12-29, stage 4 (tasks 4.1–4.2, completion gate and close-out):

- Final broader focused command against disposable local PostgreSQL: `TEST_DATABASE_URL='postgresql+psycopg://research:research@127.0.0.1:5433/research_test' uv run --offline pytest tests/test_math_tutor_demo_gateway_qa.py tests/test_math_tutor_demo_api.py tests/test_math_tutor_sessions.py tests/test_math_tutor_question_api.py tests/test_math_tutor_questions.py tests/test_math_tutor_tools.py tests/test_math_tutor_engine.py tests/test_demo_session.py tests/test_demo_testers.py -q` — `183 passed, 457 subtests passed` in `8.36s`.
- Full repository `uv run --offline ruff check .` — passed; `openspec validate ops-026-math-tutor-demo-gateway-qa --strict` — valid; planning artifacts done/skipped. No defects were found, so no separate fixes were needed; no provider, Neon or VPS access occurred.
- Updated Math Tutor progress/backlog/runbook references to mark expanded gateway QA complete; `feature-033` remains the next hosted-release change after `ops-022` and `ops-025` follow-ups. Archived this change under `openspec/changes/archive/2026-12-29-ops-026-math-tutor-demo-gateway-qa/` and marked the backlog row Done. No secrets, tokens, keys, cookies, question text or provider payloads are recorded in this evidence.
