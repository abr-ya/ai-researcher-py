# Math Tutor — Technical UI Sprint

**Status:** In progress (`feature-036` implementation; `ops-023` hosted acceptance proposed) · **Progress:** 5/6 · **Track:** Technical enabler before Math Tutor v0.1

## Goal

An invited tester signs in with an individual temporary account, opens the Math Tutor page on the VPS over HTTPS, sends one fixed question through the protected gateway to the existing LLM adapter, receives the answer, and sees that interaction recorded under their tester identity in PostgreSQL. This proves the browser, access, API, model, attribution, and database path before product teaching behavior is built.

The fixed question is an infrastructure smoke check, not a tutoring conversation or evidence that the Math Tutor product acceptance matrix passes. It must invoke the model; a health ping alone cannot prove the model and usage path.

## Scope and progress

- [x] **TUI-001 — React foundation.** Build a separately deployable React/TypeScript client with a Math Tutor placeholder page and same-origin API calls. Reuse an existing demo shell if available; do not make Movie functionality a prerequisite. Verified evidence: `demo/` builds independently of the API image (Vite 8.4.4, React 19.2), 5 offline client tests pass, production bundle inspection finds no credential or browser `X-API-Key`, secret-free `demo-client` CI job added; same-origin boundary documented in `demo/README.md` and archived change `feature-034` (2026-12-22).
- [x] **TUI-002 — Tester access.** Individual temporary credentials, revocation/suspension and protected demo sessions were implemented and verified offline in archived `feature-035` (2026-12-23); the invited sign-in flow was used in the live demo release recorded by `ops-020` (2026-12-26). The backend key stays in the gateway.
- [x] **TUI-003 — Protected gateway and hosting.** The same-origin `/api/demo/` gateway and versioned HTTPS static hosting were implemented with offline gateway/bypass checks in archived `feature-035` and exercised by the live React releases and rollback in `ops-020` (2026-12-26). The gateway supplies the upstream API key server-side. The fixed model smoke route itself belongs to TUI-004.
- [x] **TUI-004 — Bounded model smoke.** Add a demo-only, feature-gated action for one server-defined, harmless question with a short timeout and output limit. Return the response and provider-reported token usage when available; unknown usage remains unknown. Enforce per-tester request limits and a global spend/run bound before invitations.
- [x] **TUI-005 — Interaction record.** Add an Alembic-managed ordinary PostgreSQL table for a safe interaction record: tester identifier, time, fixed question identifier, bounded model answer, outcome, and reported usage. Do not store credentials, API keys, or arbitrary learner text. The gateway must derive tester identity from verified access, never a browser-supplied user ID. Show the recorded interaction and current totals for that tester on the page.
- [ ] **TUI-006 — End-to-end acceptance.** With at least two tester accounts, verify successful sign-in, page load, actual model call, answer, and matching database record; verify accounts cannot see one another's records, a revoked account is denied, limits hold, and UI/API rollback works. Record SHA, deployed UI version, API digest, environment, and redacted evidence.

## Boundary with the product sprint

After TUI-006 passes, complete the hosted Math Tutor v0.1 [development todo](mvp-0.1-todo.md): exact equation engine, checked steps, hints, safe explanations, and its own MT01–20 acceptance. Read-only preflight and offline engine work may start earlier under the one-active-change rule. The technical smoke path is not a public general-purpose prompt endpoint and is retired or kept disabled when product routes replace it. Temporary tester identities and interaction records are not the future platform user model; decide any migration to durable `user_id` in a later change.

The implementation and offline checks are in `feature-036-math-demo-model-record`. Proposed `ops-023-math-demo-live-acceptance` owns Neon dev compatibility, production activation and TUI-006. Start it only after `feature-036` is archived under the one-active-change rule. `feature-034` and `feature-035` are archived; their verified outcomes are checked above.

## Evidence log

| Date | Task | Change / commit | Evidence | Result |
|---|---|---|---|---|
| 2026-12-22 | TUI-001 | `feature-034` archive | React shell, offline client checks and secret-free CI recorded above. | Done |
| 2026-12-23/26 | TUI-002–003 | `feature-035` archive; `ops-020` archive | Tester access and gateway offline checks; hosted demo releases and rollback over HTTPS. | Done |
| 2026-12-26 | TUI-004 | `feature-036` implementation | 127 targeted API/Research/Movie/session pytest checks and Ruff passed against disposable PostgreSQL with a fake LLM; fixed prompt, 8-second/128-token cap, admission/refusal and safe failure tested. No paid call or Neon/VPS action. | Implemented and verified offline; hosted call pending TUI-006 |
| 2026-12-26 | TUI-005 | `feature-036` implementation | Alembic table, owner-filtered history/usage and concurrency checks passed on disposable PostgreSQL; 20 Vitest checks, production build and 12 React artifact checks passed; no browser key markers. No hosted record yet. | Implemented and verified offline; hosted record pending TUI-006 |
| 2026-12-26 | TUI-006 | `ops-023` proposed | Neon dev image proof, authorized VPS release, two-testers live acceptance and rollback remain to be done. | Pending |
