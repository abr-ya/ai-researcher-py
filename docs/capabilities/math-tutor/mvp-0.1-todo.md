# Math Tutor v0.1 — Development Todo

**Status:** Not started · **Progress:** 0/10 product tasks · **Last reviewed:** 2026-12-22

The separate [technical UI sprint](technical-ui-sprint.md) is now the proposed first milestone: tester access, hosted page, one bounded model call, and a persisted interaction record. Its smoke result does not complete any product task below. Reuse its client and gateway when implementing the product flow.

This checklist tracks the [product backlog](backlog.md) across several OpenSpec changes. The [MVP scope and MT01–17 acceptance matrix](mvp-0.1.md) define what must pass. When a change is active, its `tasks.md` is the implementation source of truth; update this checklist only after the outcome and its evidence are verified. No Math Tutor change is active yet.

## 1. Offline math core

- [ ] **MATH-001 — Preflight.** Record base SHA, current specs, auth/provider/UI/deployment facts, one-process assumption, reusable parts, gaps and baseline checks. Settle the first change scope. Proposed change: `feature-028-math-tutor-engine`.
- [ ] **MATH-002 — Restricted parser.** Parse bounded linear expressions with exact `Fraction` arithmetic; reject unsafe and unsupported input. Evidence: MT04–07.
- [ ] **MATH-003 — Generator and verdicts.** Generate each level from a known integer root and verify equivalent, incorrect, repeated and solved submissions. Evidence: MT01–07.

**First milestone:** the pure engine and its offline tests pass without an LLM, database migration or browser.

## 2. Usable API without a model

- [ ] **MATH-004 — Sessions and tutor policy.** Implement bounded session state, independent session secret, revision conflicts, expiry, two hint levels and safe templates. Evidence: MT08, MT12–13. Proposed change: `feature-029-math-tutor-session-api`.
- [ ] **MATH-005 — Authorized REST API.** Add create/read/message schemas and routes behind the existing API key and a disabled-by-default flag. Confirm the error envelope and OpenAPI. Evidence: offline create → wrong step → hint → correct step → solved flow.

**Second milestone:** a developer can complete an exercise through Swagger or curl with the LLM disabled.

## 3. Questions and operating limits

- [ ] **MATH-006 — Question intent adapter.** Use the existing text provider and fake to select only approved Russian explanations; return a safe fallback on invalid output or provider failure. Evidence: MT09–11. Proposed change: `feature-030-math-tutor-question-intents`.
- [ ] **MATH-007 — Quotas and safe observations.** Bound calls and sessions, measure actual work, keep unknown usage/cost unknown, and exclude learner text, solutions and secrets from observations. Evidence: MT14 and MT17.

## 4. Browser and closed hosting

- [ ] **MATH-008 — React demo.** Add level selection, step/hint/question controls, feedback, conflict recovery and new exercise to the planned React module. Keep the upstream API key in a reviewed gateway and the session secret in browser memory only. Evidence: browser flow and credential checks. Proposed changes: `feature-031-math-tutor-demo-client` and `feature-032-math-tutor-demo-gateway`.

**Dependency:** reuse the React shell and protected gateway delivered by the technical UI sprint. A local development proxy does not satisfy the production gateway gate.

## 5. Acceptance and release

- [ ] **MATH-009 — End-to-end acceptance.** Record PASS/FAIL/NOT_RUN for MT01–17 with SHA, environment and evidence. Run Ruff, disposable-database pytest, API and browser checks, Research/Movie regression, bounded live LLM smoke and closed HTTPS demo. Mandatory NOT_RUN gates block release.
- [ ] **MATH-010 — Release and closure.** Review feature flag, gateway, quotas, budget, one-process topology, UI/API version pair and rollback. Complete the approved production release and remote smoke, then archive each completed OpenSpec change and update product status. Proposed release change: `feature-033-math-tutor-demo-release`.

## Progress record

| Date | Product task | OpenSpec change / commit | Evidence | Result |
|---|---|---|---|---|
| — | — | — | No implementation evidence yet. | Not started |

Add a row when a task passes; keep failed or deferred results visible. Do not mark a box from a proposal alone. The [OpenSpec backlog](../../../openspec/backlog.md) controls which change is Proposed, In Progress or Done.
