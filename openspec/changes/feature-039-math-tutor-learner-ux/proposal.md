# Proposal

## Why

The protected Math Tutor pilot passes MT01–19 and exposes the real create/check/hint/question flow, but the current `/demo/` screen still reads as a technical pilot: the learner gets a bare level form, a single latest-message string, no session history, no clear completion step, and technical smoke/usage content in the same main view. Invited testers need a calm, self-explanatory learner journey that lets them choose an exercise, work through it with help, finish, and start another without developer guidance. This frontend UX work can proceed now while v0.1 release closure (`ops-022`/MT20, `ops-025`, `feature-038`) remains pending.

## What Changes

- Add a learner home and difficulty chooser inside the existing `/demo/` React SPA, then transition into a focused exercise workspace showing the original and current equation, one step input, clear feedback and an in-memory session timeline of attempts, hints and questions.
- Separate Hint and Ask Tutor actions with pending, limit, safe explanation/fallback and degraded-feedback presentation; preserve server-authoritative verdicts and never compute answers or equivalence in the browser.
- Add a server-confirmed completion panel with next-exercise selection, confirmation before discarding active work, and clear recovery states for expiry, stale revision, network/service failure, disabled Math Tutor and tester suspension/sign-out.
- Replace the technical-looking main page styling with a responsive, accessible learner layout (320/390/768 px and desktop, keyboard focus, labelled actions, readable equations and live status), keeping all learner copy free of developer vocabulary, token counts, cost and raw JSON.
- Isolate the existing fixed-model-smoke technical section from the learner flow so its endpoint, persistence and tests remain intact without competing with the learner journey.
- Add offline Vitest/jsdom coverage for the learner flow, recovery, privacy boundary, accessibility basics and production asset scan; update `demo/README.md` and the Math Tutor v0.2 progress/backlog references as local UX stages complete.

Out of scope: hosted deployment and hosted learner acceptance (`UX-008`/`UX-009`), v0.1 release closure (`ops-022`, `ops-025`, `feature-038`), backend/API/gateway/schema changes, new auth/identity/SSO, durable progress or learner history, analytics, new curriculum/fraction content, provider or budget changes, and selective-release tooling. Preflight shows the hosted UX release must be a separate follow-up after v0.1 closure because this change cannot hold the single active OpenSpec slot while `ops-022` runs.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `demo-client`: Add the learner home, workspace timeline, contextual help, completion/next-exercise and recovery behavior, and separate the technical fixed-model-smoke presentation from the learner path while preserving the existing authentication, API, privacy and recovery boundaries.

## Impact

- **Layers:** `auth` at the existing browser/gateway boundary (reused read-only; no credential or ownership rule changes), `ci` (existing `demo-client` job runs `npm ci`, `npm test`, `npm run build`; no workflow change expected), and `docs` (demo usage, v0.2 progress/backlog). Implementation is confined to `demo/` React/TypeScript/CSS/tests and local documentation.
- **APIs:** Reuses the existing `/api/demo/v1/session` and `/api/demo/v1/math-tutor/*` contracts and `mathTutorClient.ts`; no Python API, database migration, provider configuration or deployment change.
- **Risks:** Responsive and keyboard behavior need local browser checks beyond jsdom; the technical smoke UI must remain covered without leaking into the learner path. Hosted rollout remains blocked on v0.1 release prerequisites and is not claimed by this change.
