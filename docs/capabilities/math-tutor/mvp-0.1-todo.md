# Math Tutor v0.1 — Development Todo

**Status:** In progress · **Progress:** 3/10 product tasks · **Last reviewed:** 2026-12-27

This checklist tracks the [canonical product backlog](backlog.md) across the existing `feature-028`–`033` OpenSpec slices. The [MVP scope and MT01–20 acceptance matrix](mvp-0.1.md) define the product gate; the [draft API](api-contract.md) holds proposed wire behavior. `feature-028-math-tutor-engine` is archived, with its `tasks.md` recording completed implementation and evidence for MATH-001–003. Mark a product box only after verified evidence, not from a proposal. TUI-006 core acceptance is complete in archived `ops-023-math-demo-live-acceptance`, with deferred post-release QA in proposed `ops-025-math-demo-post-release-qa`.

The [technical UI sprint](technical-ui-sprint.md) has TUI-001–006 complete: TUI-004–005 were implemented and verified offline in archived `feature-036-math-demo-model-record`, and TUI-006 hosted acceptance was completed in archived `ops-023-math-demo-live-acceptance` (deferred rollback/log QA in proposed `ops-025`). Its fixed model smoke and attributed record do not complete any MATH task. The offline engine can be planned/read locally now; the hosted product release waits for `ops-022`, the `ops-025` follow-up and the product work below.

The detailed backend implementation checklist for MATH-001–007 is [backend-todo-0.1.md](backend-todo-0.1.md); it expands these lead tasks without replacing this canonical checklist or the acceptance matrix.

## 1. Offline math core — `feature-028`

- [x] **MATH-001 — Preflight.** Record base SHA, active change slot, canonical contracts, actual provider/tool API, demo tester/gateway behavior, worker topology, reusable parts/gaps and baseline. Settle the first change scope.
- [x] **MATH-002 — Safe parser.** Build bounded AST parsing and exact SymPy Integer/Rational arithmetic from validated tokens only; reject injection and unsupported syntax. Evidence: MT04–07.
- [x] **MATH-003 — Generator and verdicts.** Generate each level from a known integer root and verify equivalent, incorrect, repeated and solved submissions. Evidence: MT01–07.

**Gate:** independent engine tests pass without API, LLM, database migration or browser.

## 2. Usable API without a model — `feature-029`

- [ ] **MATH-004 — Sessions and policy.** Implement bounded audience/owner-bound state, independent hashed token, revision conflicts, expiry, two hint levels and safe templates. Evidence: MT08, MT12–13, MT19.
- [ ] **MATH-005 — Authorized REST API.** Add create/read/message schemas and routes behind the existing API key and a disabled-by-default flag. Settle new error mappings in the spec. Evidence: offline create → wrong step → hint → correct step → solved flow and OpenAPI.

**Gate:** a developer completes a generated exercise through curl/Swagger with the LLM disabled.

## 3. Questions and operating limits — `feature-030`

- [ ] **MATH-006 — Typed tools and question intents.** Implement and independently test `analyze_equation`, `validate_step` and `check_solution`; reuse the provider/fake for bounded model-selected `analyze_equation` and approved Russian explanation intents. Evidence: MT09–11, MT18, fake tests and one budgeted real tool smoke.
- [ ] **MATH-007 — Limits and observations.** Bound sessions, per-owner/global rates, provider calls/deadlines and concurrency; record actual safe usage and defensible cost or null. Evidence: MT14, MT17. Privacy and essential limits apply from the first implementation.

## 4. Protected browser — `feature-031` and `feature-032`

- [ ] **MATH-008 — Demo adapters and React screen.** Extend the existing protected `demo/` SPA and gateway with product session operations, owner checks, level/step/hint/question flow, recovery and no browser API key/answer. Evidence: MT16, MT19, two-tester isolation and offline client checks.

**Dependency:** reuse the completed TUI-001–003 shell/access/hosting; complete or verify TUI-004–006 before the hosted product release.

## 5. Acceptance and release — `feature-033`

- [ ] **MATH-009 — End-to-end acceptance.** Record PASS/FAIL/NOT_RUN with SHA, environment and evidence for MT01–20. Run Ruff, disposable-database pytest, API and browser checks, Research/Movie regression, bounded live LLM tool smoke and closed HTTPS demo. Mandatory NOT_RUN gates block release.
- [ ] **MATH-010 — Release and closure.** Review feature flag, gateway, quotas, budget, worker topology, API/UI version pair and rollback. Complete an approved production release and remote smoke after TUI-006 (archived `ops-023`), `ops-022` readiness and the `ops-025` deferred QA, then archive the completed change and update product status.

## Progress record

| Date | Product task | OpenSpec change / commit | Evidence | Result |
|---|---|---|---|---|
| 2026-12-26 | MATH-001 | `feature-028`, stage 1 | Base `96018a9`; local code/contract/topology inventory and exact verdict reconciliation in `tasks.md`; SymPy 1.14.0 locked; exact-rational assertion, strict OpenSpec validation and `uv run ruff check .` passed. No Math engine tests existed yet; no PostgreSQL/provider call. | Passed |
| 2026-12-26 | MATH-002 | `feature-028`, stage 2 | Offline bounded AST parser and exact rational evaluation; 7 `unittest` cases passed for valid, fractional, negative and unsafe input, plus all resource limits; targeted Ruff passed. See change `tasks.md` for commands. | Passed |
| 2026-12-26 | MATH-003 generator | `feature-028`, stage 3 | 100 fixed seeds per level and both forms per level passed; generated equations reparse to one specified integer root; learner view exposes only level/equation. 9 offline tests and targeted Ruff passed. Verdict half of MATH-003 remains open. | Partial |
| 2026-12-27 | MATH-003 verdicts | `feature-028`, stage 4 | Exact-root alternatives, wrong/unsafe/unchanged proposals, isolated signed integer completion and safe verdict shape passed 14 offline `unittest` cases; targeted Ruff passed. See change `tasks.md` for exact commands. | Passed |

Add a row when a task passes; keep failed or deferred results visible. The [OpenSpec backlog](../../../openspec/backlog.md) controls change status.
