# Design

## Context

See `proposal.md` for motivation and `specs/demo-client/spec.md` for the behavior contract.

Preflight findings (2026-12-31, `master` at `4291a98`):

- The demo is an independent React 19 / TypeScript / Vite application under `demo/` with no router dependency. It is built by `npm ci && npm test && npm run build` and never enters the Python API image. The existing `demo-client` job in `.github/workflows/ci.yml` runs the same checks on Linux.
- `demo/src/MathTutorPage.tsx` owns tester session restore/sign-in/sign-out, the fixed model-smoke history/action, development fixtures and renders `MathExercise`. `MathExercise.tsx` owns Math session creation, reading, messaging, revision reconciliation and error recovery. `mathTutorClient.ts` is the strict same-origin parser for the three documented demo Math operations; it already maps 401/404/409/429/503 and suspended responses without browser persistence.
- The browser authenticates with the existing HttpOnly signed tester cookie; same-origin `/api/demo/*` requests are proxied by Nginx with the API key injected server-side. The Math token stays in memory and is sent only in `X-Math-Session-Token`.
- Current learner-facing limitations match the v0.2 backlog: the level chooser is a bare select, feedback is a flat newest-message list with no attempt history, there is no learner home/completion step, technical fixed-smoke content and usage numbers sit in the main view, and there is no dedicated responsive/accessibility styling.
- Current local baseline: `npm test` passes `54` tests in `3` files; `npm run build` succeeds; `uv run --offline ruff check .` passes; `openspec list` showed no active change before this promotion.
- v0.1 acceptance is archived with MT01–19 `PASS`; MT20 remains `NOT_RUN` and is transferred to `ops-022`. `feature-038`/`MATH-010` remain blocked by `ops-022` and `ops-025`.

## Goals / Non-Goals

**Goals:**

- Deliver a calm, self-explanatory learner journey inside the existing protected `/demo/` flow: home and level choice, exercise workspace, step timeline, contextual help, completion/next exercise and recovery.
- Preserve the existing API contract, server-authoritative math, tester authentication, same-origin gateway, in-memory privacy and recovery semantics.
- Isolate the technical fixed-model-smoke presentation from learner-facing content without removing its endpoint, persistence or test coverage.
- Provide responsive and accessible layout and local offline checks for UX-001–UX-007.

**Non-Goals:**

- Hosted deployment, protected HTTPS learner acceptance, tester handoff and release evidence (`UX-008`–`UX-009`); these are a follow-up change after v0.1 closure (`ops-022`, `ops-025`, `feature-038`).
- New Python API routes, schemas, auth/session behavior, database migrations, provider settings or selective-release tooling.
- Durable learner history/progress, analytics, identity/SSO, new curriculum, fractions, tutoring-model behavior changes and a standalone frontend.

## Decisions

### D1. Keep one protected page and local view state

Stay inside `MathTutorPage` and the existing `/demo/` SPA; do not add a router dependency, new server route or `/demo/math-tutor` deep link. Model the learner journey with explicit local view state (`home`, `workspace`/active, `solved`/completion, `recovery`) and small presentational components: learner home with level choices, equation display, step form, session timeline, tutor help, completion panel and recovery state. Technical fixed-model smoke moves behind a secondary technical view control in the same protected page. This keeps the change frontend-only and avoids Nginx/routing work.

### D2. Reuse the existing Math API client unchanged

Keep `mathTutorClient.ts` as the single browser API boundary. Do not duplicate fetch/parsing logic or add math verdict logic to React; the server snapshot is authoritative for `current_equation`, status, revision, hint level, remaining messages and feedback. Consolidate session actions and reconciliation into one container/hook so the learner components only render safe server data and dispatch actions.

### D3. Build the timeline from server-returned transitions, in memory

Represent the dialogue as an in-memory, newest-first list of chat exchanges derived from each successful server response: accepted/rejected/unsupported/no-progress step, hint, explanation/refusal/off-topic/fallback question, and degraded label where applicable. Each exchange pairs the learner request (step text, question text, or "Запрошена подсказка") with the tutor response and is rendered in a bounded chat-style panel above the inputs. The dialogue holds no token, raw model text or hidden root; it is cleared on sign-out, suspension, expiry or confirmed new exercise. Use a session epoch/request guard so late responses from a replaced session cannot update the current view. Do not persist the dialogue or token in local/session storage, URLs or cookies.

### D4. Preserve the technical smoke as a secondary view

Extract the fixed-model-smoke UI from the primary learner view into a clearly labeled secondary technical view (development fixtures remain development-only). Keep the existing `modelSmoke` client, routes, history/usage behavior and tests. Learner-facing views must not show technical-sprint labels, token counts, cost or raw JSON. Removing the technical client was rejected because it would discard verified TUI-004–005 behavior outside this UX scope.

### D5. Completion, next exercise and restart

Render a completion panel only when the server returns `status: "solved"`, showing the solved equation and success feedback. Offer "next exercise" (reuse the same level, creating a new server session) and a choice to return to the learner home. Starting a new exercise/restarting while an active session has progress requires an in-page confirmation that preserves the current session until confirmed; after confirmation the previous token and timeline are discarded. Do not use `window.confirm` because it is hard to test and less accessible.

### D6. Recovery remains server-first and explicit

Retain the existing 409/ambiguous-failure behavior: read the session through `get`, wait for an explicit retry, and never automatically replay a mutation. Map 404/expired/evicted/restarted sessions to a clear start-new-exercise state; map disabled/limit/unavailable states to safe messages with an appropriate home/retry action; map 401/suspension to the existing parent access callback. Recovery views must not invent an equation, verdict or turn.

### D7. Responsive and accessible layout with plain CSS

Add a small local stylesheet (no UI/component dependency). Use a mobile-first single-column learner flow: keep the bounded newest-first chat dialogue above the inputs, with start and help controls reachable on phones, allow equations/chat messages to wrap without horizontal overflow, and keep controls keyboard operable with visible focus. Use semantic headings, labels, `role="status"`/`aria-live` for pending/feedback and `role="alert"` for errors; never rely on color alone. JSDOM covers roles/labels/order assertions; a local browser check covers viewport and visual layout at 320/390/768 px and desktop.

### D8. Hosted rollout is a separate follow-up

Preflight shows the one-active-change rule and the pending `ops-022` rollback/MT20 gate make it unsafe to keep this change active for hosted deployment. This change stops at local UX acceptance (UX-001–UX-007); UX-008–UX-009 will be proposed and approved after v0.1 closure (`ops-022`, `ops-025`, `feature-038`). v0.2 hosted release remains pending and no deployment is performed here.

### D9. Owner-approved VPS-backed local-frontend check for UX-007

On 2026-12-31 the owner chose to verify the local frontend against the existing hosted VPS demo gateway through the documented local Vite development proxy, like the earlier demo verification, because Docker/local PostgreSQL is unavailable on this workstation. The check is read-only for VPS files, containers and configuration: it does not deploy, change settings, restart services, or alter the database; it uses existing active testers without recording identifiers or secrets and makes no Ask Tutor/model call (no provider spend). The development proxy forwards the remote target `Origin` (or `DEMO_DEV_ORIGIN`) so the exact-Origin demo gateway accepts local mutations while production origin enforcement stays unchanged. Results are redacted booleans/status counts in the change verification notes.

## Risks / Trade-offs

- **Refactor regresses recovery/privacy** -> Keep `mathTutorClient.ts` unchanged, adapt existing `MathExercise`/`MathTutorPage` tests to the new presentation and add focused tests for timeline, confirmation, late responses and new-exercise cleanup.
- **JSDOM cannot prove visual responsiveness** -> Pair DOM/accessibility assertions with documented local browser checks at 320/390/768 px and desktop; add no browser dependency unless later evidence requires it.
- **Technical smoke becomes harder to find** -> Keep a visible secondary technical control for active testers and preserve its existing tests; learner copy stays clean.
- **Timeline grows unbounded in a long session** -> Session has at most 40 processed messages; cap the rendered timeline (for example the latest 40 events) and keep the full session data only in server-safe snapshots.
- **Hosted v0.2 release is delayed** -> Intentional; v0.2 publication waits for v0.1 closure and explicit release approval, preventing bypass of MT20/`ops-022`.

## Migration Plan

No database, API or configuration migration is planned. Implement only `demo/` client code, styles, tests and local documentation; deploy later through the existing React release/selective pipeline as a separate approved change after v0.1 closure. The rollback target remains the previously published demo version; the existing protected gateway and API image stay untouched.
