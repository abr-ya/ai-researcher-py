# Math Tutor — Technical UI Sprint

**Status:** In progress (`feature-034-math-demo-react-shell` planning) · **Progress:** 0/6 · **Track:** Technical enabler before Math Tutor v0.1

## Goal

An invited tester signs in with an individual temporary account, opens the Math Tutor page on the VPS over HTTPS, sends one fixed question through the protected gateway to the existing LLM adapter, receives the answer, and sees that interaction recorded under their tester identity in PostgreSQL. This proves the browser, access, API, model, attribution, and database path before product teaching behavior is built.

The fixed question is an infrastructure smoke check, not a tutoring conversation or evidence that the Math Tutor product acceptance matrix passes. It must invoke the model; a health ping alone cannot prove the model and usage path.

## Scope and progress

- [x] **TUI-001 — React foundation.** Build a separately deployable React/TypeScript client with a Math Tutor placeholder page and same-origin API calls. Reuse an existing demo shell if available; do not make Movie functionality a prerequisite. Verified evidence: `demo/` builds independently of the API image (Vite 8.4.4, React 19.2), 5 offline client tests pass, production bundle inspection finds no credential or browser `X-API-Key`, secret-free `demo-client` CI job added; same-origin boundary documented in `demo/README.md` and archived change `feature-034` (2026-12-22).
- [ ] **TUI-002 — Tester access.** Create individual revocable temporary credentials for a small invited group. Protect both the page and gateway; keep credentials and the backend API key out of the browser bundle and Git.
- [ ] **TUI-003 — Protected gateway and hosting.** Deploy versioned static assets to the VPS over HTTPS. Forward only an allowlisted smoke route through a same-origin gateway that supplies the upstream API key server-side. Verify direct-backend, header-injection, and cross-origin bypass attempts fail.
- [ ] **TUI-004 — Bounded model smoke.** Add a demo-only, feature-gated action for one server-defined, harmless question with a short timeout and output limit. Return the response and provider-reported token usage when available; unknown usage remains unknown. Enforce per-tester request limits and a global spend/run bound before invitations.
- [ ] **TUI-005 — Interaction record.** Add an Alembic-managed ordinary PostgreSQL table for a safe interaction record: tester identifier, time, fixed question identifier, bounded model answer, outcome, and reported usage. Do not store credentials, API keys, or arbitrary learner text. The gateway must derive tester identity from verified access, never a browser-supplied user ID. Show the recorded interaction and current totals for that tester on the page.
- [ ] **TUI-006 — End-to-end acceptance.** With at least two tester accounts, verify successful sign-in, page load, actual model call, answer, and matching database record; verify accounts cannot see one another's records, a revoked account is denied, limits hold, and UI/API rollback works. Record SHA, deployed UI version, API digest, environment, and redacted evidence.

## Boundary with the product sprint

After TUI-006 passes, start the Math Tutor v0.1 [development todo](mvp-0.1-todo.md): exact equation engine, checked steps, hints, safe explanations, and its own MT01–17 acceptance. The technical smoke path is not a public general-purpose prompt endpoint and is retired or kept disabled when product routes replace it. Temporary tester identities and interaction records are not the future platform user model; decide any migration to durable `user_id` in a later change.

Implement this sprint through small OpenSpec changes under the repository's one-active-change rule. `feature-034-math-demo-react-shell` is the current planning change; its checklist item remains open until implementation and verification pass.

## Evidence log

| Date | Task | Change / commit | Evidence | Result |
|---|---|---|---|---|
| — | — | — | No implementation evidence yet. | Not started |
