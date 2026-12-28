# Tasks

## 1. Math demo client contract

- [x] 1.1 Add a typed client for create, read, and message on the relative demo Math routes, with bounded response parsing and safe status classification; verify targeted offline client tests cover successful snapshots, malformed bodies, 401/suspended, 404, 409, 429, and 503.
- [x] 1.2 Verify request tests assert same-origin credentials, exact `X-Math-Session-Token` use after creation, current `expected_revision`, and absence of browser `X-API-Key`, token URLs, and persistence calls.

## 2. Exercise screen

- [x] 2.1 Add the signed-in exercise view for level selection, creation, current/initial equation, step, hint, question fallback, feedback, remaining turns, solved state, and new exercise; verify offline interaction tests for create, wrong/accepted/solved steps, two hints, fallback label, and disabled/limit states.
- [x] 2.2 Add accessible pending, status, and error presentations with labelled keyboard-operable controls and escaped text rendering; verify client tests for duplicate-submit blocking, markup-like response text, and no fabricated answer.
- [x] 2.3 Update `demo/README.md` with the local Math exercise flow, memory-only token, and development commands; verify `npm test` and `npm run build` in `demo/`.

## 3. Recovery and access changes

- [x] 3.1 Reconcile 409 and ambiguous message failures with one GET and no automatic replay; clear unavailable sessions and offer a new exercise; verify offline tests for stale revision, uncertain success, expiry/restart, and deliberate retry.
- [x] 3.2 Clear Math state on sign-out, suspension, revocation, and reload, ignoring late responses; verify offline tests for each access transition and no cross-tester display leak.
- [x] 3.3 Verify the existing fixed smoke and tester login behavior still passes `npm test`, and inspect the production build for browser credentials and Math token persistence.

## 4. Local pilot gate

- [x] 4.1 Run a protected local/dev browser exercise through the existing gateway with an active tester: create, incorrect/equivalent step, hint, fixed question fallback, solved/new exercise, conflict or expiry recovery; record environment, command or steps, and redacted results in this file. No model or hosted release is required.
- [x] 4.2 Run `openspec validate feature-031-math-tutor-demo-client --strict`, record the final client test/build and browser-pilot evidence, and update the MATH-008 product todo only after its verified outcome.

## Workflow follow-up

- Archive after all tasks and the repository's review gates are complete; update the backlog row to Done then.

## Verification (2026-12-28)

- Local pilot environment: Chromium 158 headless at `http://localhost:5173/demo/` via Vite; local FastAPI at `127.0.0.1:8000`; disposable `docker/compose.test.yml` PostgreSQL at `127.0.0.1:5433`, migrated with `uv run alembic upgrade head`. `MATH_TUTOR_ENABLED=true`, exact local Origin, local-only API key and tester, fixed model smoke/provider disabled. No Neon or VPS mutation.
- Browser actions: signed in, created a server-generated exercise, submitted an incorrect `x=1000`, submitted a swapped-side equivalent equality, requested a hint, asked a question and saw the labelled fixed fallback, submitted the exact isolated result, and selected a new exercise. Headless Chromium/CDP run (`node /tmp/feature031-browser-pilot.mjs`) reported all eight checks passed; no key, token, private root or tester secret is recorded here.
- Restart recovery: created a new exercise, restarted only the local API, then requested a hint in the same browser page. `node /tmp/feature031-browser-recovery.mjs recover` reported that the missing session was cleared and a new exercise was offered. The offline client suite separately covers 409 reconciliation and uncertain outcomes.
- Final checks: `cd demo && npm test` passed 53/53; `cd demo && npm run build` passed TypeScript and Vite production build; `TEST_DATABASE_URL=postgresql+psycopg://research:research@127.0.0.1:5433/research_test uv run pytest -q tests/test_math_tutor_demo_api.py` passed 5/5; `openspec validate feature-031-math-tutor-demo-client --strict` passed. Production JS scan found no `X-API-Key`, `LLM_API_KEY`, `DEMO_DEV_API_KEY`, `localStorage`, `sessionStorage`, `indexedDB`, or local test key/token literals. The MATH-008 product todo is marked complete with this evidence.
