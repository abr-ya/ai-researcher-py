# Design

## Context

See `proposal.md`. The existing `demo/` SPA already restores tester access, handles sign-in/out and suspension, runs a separate fixed-model smoke, and has an offline Vitest suite. `feature-032` supplies the three same-origin Math Tutor demo operations. The Math API returns the token only on create, a safe snapshot on reads/messages, and uses `expected_revision` for mutations. Sessions live in process memory and can disappear after expiry or restart.

## Goals / Non-Goals

**Goals:**

- Add one exercise view to the existing signed-in page, preserving its technical smoke and tester-access flow.
- Treat server snapshots and feedback as authoritative; make recovery explicit when mutation outcome is uncertain.
- Keep the Math token and display history private for the lifetime of the page only.

**Non-Goals:**

- Add routing, persistence, browser-side math evaluation, or a new backend contract.
- Treat the fixed question fallback as model tutoring or ship a hosted product release.

## Decisions

1. **Use a small Math API client module and a child exercise view.** The client owns typed parsing and status classification for create/read/message; the view owns form and in-memory session state. The parent `MathTutorPage` continues to own tester access and clears the child view when access changes. This keeps the existing fixed smoke path independent. Extending the smoke client would mix unrelated response contracts; a new app or router would add deployment surface without need.
2. **Hold one active Math session in component memory.** Save the creation token beside the safe snapshot and optional display-only conversation. Do not write it to local/session storage, URL, cookies, or logs. A reload begins without an exercise even if the tester cookie restores access. This deliberately gives up Math session restoration after reload because the server does not return the token again.
3. **Classify responses at the boundary.** Parse create/read/message bodies into bounded snapshot/feedback types before rendering. Detect the existing suspended notice and 401 before parsing product data; classify 404 on create as disabled and 404 on read as unavailable session. Treat 429/503 and malformed responses as safe failure or limit states. Use text rendering in React. The browser sends the Math token only as `X-Math-Session-Token`, uses `credentials: same-origin`, and never supplies `X-API-Key`.
4. **Reconcile once, without replay.** For a 409 or uncertain message result, perform GET with the current token and display the resulting snapshot. The user can then edit and deliberately submit again using the new revision. If GET yields 404, clear the session and offer creation. A local pending guard prevents duplicate submissions. An access epoch or unmount guard prevents late responses from restoring state after sign-out or suspension. Automatic mutation retries could spend a turn twice, so they are excluded.
5. **Keep the UI simple and accessible.** Use labelled level, step and question controls, a hint button, pending/alert/status regions, and a solved/new-exercise presentation. Show server feedback and remaining count; mark `fallback` with `degraded=true` as temporary. The display conversation is a local convenience and is discarded with the token. No generated next step or answer is inferred in the UI.

## Risks / Trade-offs

- [Session disappears on page reload or server restart] → Explain this in the exercise view and offer a new exercise; never attempt token restoration from persistence.
- [Late network response after tester access changes] → Clear child state on access transition and ignore responses from an earlier access epoch.
- [Mutation succeeded while its response was lost] → Read before retry and require a new explicit user action; no automatic replay.
- [Backend and client response shapes diverge] → Keep strict parsers and offline fixtures tied to the published Math contract; show a safe failure on unexpected data.

## Migration Plan

This is a static client change with no migration. The existing SPA build and demo release mechanism remain available; hosted rollout is reserved for `feature-033`. Reverting the client artifact removes the exercise view without changing API or stored data.
