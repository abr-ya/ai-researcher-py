# Design

## Context

See [proposal.md](proposal.md) and [the session API delta](specs/math-tutor-session-api/spec.md). `feature-028` provides an internal exact engine but no session or route. `app/main.py` mounts versioned routes behind the API-key dependency. The production image runs one Uvicorn process and Compose defines one API service; `demo/` and its tester cookie are separate and will be connected in `feature-032`. `tests/conftest.py` requires disposable PostgreSQL for pytest even when a test does not use a database.

## Goals / Non-Goals

**Goals:** Make the engine usable through the documented direct REST contract, establish a safe session boundary reusable by a later demo adapter, and make the question placeholder visibly honest.

**Non-Goals:** Treat the shared API key as a learner identity, persist a lesson, call the provider, expose a browser route, or add a new database table.

## Decisions

1. **One application-owned, bounded in-memory store.** Initialize the store on `app.state`, not as a module global, so app instances and tests remain isolated. Keep at most 100 retained sessions; expire them on store operations and refuse creation at capacity with fixed 503. Each private record holds the generated engine state, token digest, audience, optional owner ID for the later demo adapter, safe current equation, status, revision, hint level, remaining turns, expiry and latest feedback. No SQL layer is needed. A shared store would add a dependency before the one-process topology requires it; if topology changes, settle that separately before enablement.
2. **Independent opaque token and audience boundary.** Generate at least 128 random bits for each session, return the raw token once, keep only SHA-256 digest and compare digests with `secrets.compare_digest`. Direct API routes always pass the `direct` audience and no owner. The service requires both the token and matching audience; `feature-032` will pass the verified tester ID as the owner for `demo`. The API key remains a transport gate, not a principal. Hide unknown, expired, wrong-token, foreign-owner and wrong-audience cases behind the same 404. Reject the raw token in URLs and logs.
3. **Short critical sections for revisioned state.** Use a store guard for map admission and expiry cleanup, and a per-session guard for read/check/transition. Check `expected_revision`, terminal state and turn budget before a transition. A processed message changes exactly one revision and one turn; accepted steps replace the current equation and reset hints. Reads do not extend idle expiry; processed messages do, within the absolute two-hour cap. No provider work occurs here. The later model slice must reserve work and release guards before network I/O.
4. **Strict schemas and fixed failure mapping.** Add a Pydantic discriminated union for step, hint and question bodies and `extra="forbid"`; do not permit candidate equations or roots at creation. Use the existing error envelope and its `http_error` fallback for 409 and 429. This preserves the current demo smoke 429 code, which is tested in `tests/test_demo_model_smoke_api.py`. Use 404 for expired sessions; do not build a tombstone map or 410. Use 503 at session capacity and 429 when a session's turn budget is exhausted. Set `Cache-Control: no-store` for every Math API response, including errors.
5. **No model for the first question path.** A question consumes a turn and returns one fixed Russian message with `code="fallback"` and `degraded=true`; it neither echoes nor stores the question, and never invokes the LLM adapter. The later `feature-030` replaces this branch with bounded, verified model intents. Hints use two reviewed Russian templates selected from safe structure/operation categories of the current equation; if classification cannot choose a useful operation, use a generic equality principle. Neither hints nor feedback contain the root or a computed next equality.
6. **Keep a focused offline gate.** Add direct unit and TestClient checks in a `unittest.TestCase` module runnable without `tests/conftest.py` through `uv run python -m unittest discover`. Normal CI pytest still collects it and runs against its existing disposable PostgreSQL. Verify the complete direct flow, token/audience/expiry/revision/limit boundaries, fixed fallback and no leakage. Run targeted Ruff and strict OpenSpec validation; full hosted and React checks belong to later changes.

## Risks / Trade-offs

- **Process restart loses a session** → The REST client reads by token when possible and offers a new exercise on 404; no durable history is promised.
- **A shared API key cannot identify learners** → Require an independent per-session token and bind demo sessions to a verified tester only when the adapter is built.
- **Global 409/429 code changes would alter existing demo behavior** → Retain `http_error` for these statuses until a separately approved error-contract change.
- **A 4–5-hour target may be exceeded by security edge cases** → Keep `feature-029` backend-only, verify the bounded flow before starting gateway/UI, and report actual time and unresolved gates rather than weakening checks.

## Migration Plan

No schema migration. The flag defaults to off, so deployment of the API image does not activate Math Tutor. A developer can enable it only in an authorized environment after one-process topology and capacity are confirmed; rollback disables the flag or restores the previous image. A later gateway and client must use the same three logical operations without placing the API key in the browser.
