# Math Tutor v0.1 — Development Todo

**Status:** In progress · **Progress:** 9/10 product tasks · **Last reviewed:** 2027-01-01

This checklist tracks the [canonical product backlog](backlog.md) across the existing `feature-028`–`038` OpenSpec slices. The [MVP scope and MT01–20 acceptance matrix](mvp-0.1.md) define the product gate; the [draft API](api-contract.md) holds proposed wire behavior. `feature-028`, `feature-029`, `feature-032`, and `feature-031` are archived with engine, direct API, demo gateway, and browser pilot evidence. Mark a product box only after verified evidence, not from a proposal. TUI-006 core acceptance is complete in archived `ops-023-math-demo-live-acceptance`, with deferred post-release QA in proposed `ops-025-math-demo-post-release-qa`.

The [technical UI sprint](technical-ui-sprint.md) has TUI-001–006 complete: TUI-004–005 were implemented and verified offline in archived `feature-036-math-demo-model-record`, and TUI-006 hosted acceptance was completed in archived `ops-023-math-demo-live-acceptance` (deferred rollback/log QA in proposed `ops-025`). Its fixed model smoke and attributed record do not complete any MATH task. The engine and direct session API have passed their offline checks; `feature-030` and `feature-037-math-tutor-question-qa` are archived with the bounded model question path, offline verification and live/degraded smoke. Hosted product acceptance is split into `feature-033-math-tutor-acceptance` (`MATH-009`); controlled release and closure are `feature-038-math-tutor-demo-release` (`MATH-010`). `feature-033` records the historical MT01–19 PASS and MT20 NOT_RUN-at-handoff ledger; the transferred MT20 rollback/restore check passed in `ops-022` with live evidence on 2027-01-01. `MATH-009` acceptance evidence and MT20 handoff are complete. `feature-038` still owns controlled product release and closure after `ops-022` is archived and the separate `ops-025` QA prerequisite is resolved.

This is the single product progress checklist. Detailed implementation steps and their verification live in each OpenSpec change `tasks.md`; the [archived engine change](../../../openspec/changes/archive/2026-12-27-feature-028-math-tutor-engine/tasks.md) records completed MATH-001–003 work.

## Delivery path and checkpoints

| Phase | OpenSpec change | Deliverable a tester or developer can verify |
|---|---|---|
| Complete foundation | `feature-028` | Exact offline engine: generated equations, equivalent-step checks and completion verdicts. |
| Complete direct API | `feature-029` | Through curl/Swagger: create an exercise, submit steps, request up to two hints and finish; free questions receive a clearly labelled fixed fallback. Target: 4–5 focused engineering hours for this backend slice only. |
| Complete protected demo API | `feature-032` | Signed-in tester calls the same session flow through the demo gateway; ownership and creation limits passed the local gate. |
| Complete local/dev browser pilot | `feature-031` | Tester uses the existing React page for exercise → steps → hints → fixed question fallback, including recovery from expiry/revision conflict. This is the first testable end-to-end browser flow. |
| Later: model questions | `feature-030` | Bounded model-assisted answers replace the fixed fallback; tool, failure and usage limits are verified offline; live smoke/manual QA are tracked in `feature-037-math-tutor-question-qa`. |
| Complete acceptance (archived) | `feature-033` | MT01–19 PASS; MT20 was NOT_RUN at handoff and later passed in `ops-022`; integration guidance, closed HTTPS/live/degraded checks and redacted evidence (expanded gateway QA completed in archived `ops-026`). |
| Later: hosted release | `feature-038` | Controlled production rollout, rollback evidence and closure after `feature-033` acceptance, `ops-022` readiness and `ops-025` QA. |

**Near-term milestone:** `feature-029` and `feature-032` are complete; `feature-031` supplies the verified React browser flow, and archived `feature-033` records closed HTTPS/live/degraded acceptance evidence with integration guidance. `MATH-009` acceptance evidence and handoff are complete; MT20 live selective-release/rollback evidence passed in `ops-022` and is recorded there. The hosted release still waits for `ops-022` archive, `ops-025` QA and `feature-038`/MATH-010. The 4–5-hour target applies to `feature-029` alone; the gateway and client require their own work and verification. Keep one OpenSpec change active at a time.

### Completed foundation — `feature-028`

- [x] **MATH-001 — Preflight.** Record base SHA, active change slot, canonical contracts, actual provider/tool API, demo tester/gateway behavior, worker topology, reusable parts/gaps and baseline. Settle the first change scope.
- [x] **MATH-002 — Safe parser.** Build bounded AST parsing and exact SymPy Integer/Rational arithmetic from validated tokens only; reject injection and unsupported syntax. Evidence: MT04–07.
- [x] **MATH-003 — Generator and verdicts.** Generate each level from a known integer root and verify equivalent, incorrect, repeated and solved submissions. Evidence: MT01–07.

**Gate:** independent engine tests pass without API, LLM, database migration or browser.

## Near-term end-to-end work: first browser pilot

### 1. Usable API without a model — `feature-029`

- [x] **MATH-004 — Sessions and policy.** Implement bounded audience/owner-bound state, independent hashed token, revision conflicts, expiry, two hint levels, safe templates and a fixed free-question fallback. Evidence: MT08, MT12–13, MT19.
- [x] **MATH-005 — Authorized REST API.** Add create/read/message schemas and routes behind the existing API key and a disabled-by-default flag. Preserve the published error envelope; verify offline create → wrong step → hint → accepted step → solved flow, question fallback and OpenAPI. The 4–5 focused-hour target covers this backend slice only.

**Gate:** a developer completes a generated exercise through curl/Swagger with the LLM disabled.

### 2. Protected demo gateway — `feature-032`; React pilot — `feature-031`

- [x] **MATH-008 — Demo adapters and React screen.** First add tester-bound demo adapters in `feature-032`, then extend the protected `demo/` SPA in `feature-031` with exercise creation, steps, hints, labelled question fallback and recovery. Evidence: MT16, MT19, two-tester isolation, per-tester creation limits and offline client checks. The first local/dev browser pilot passed after both changes.

**Dependency:** reuse the completed TUI-001–006 shell/access/hosting. `feature-032` passed its minimal local gate and medium-priority `ops-026-math-tutor-demo-gateway-qa` completed the expanded gateway matrix (archived 2026-12-29). The local browser pilot passed in `feature-031`; model tutoring (`feature-030`/`feature-037`) is archived, acceptance evidence and integration guidance are archived in `feature-033` with MT20 transferred to `ops-022`, and controlled release (`feature-038`) remains a later gate.

## Later MVP work: model answers and hosted release

### 3. Questions and operating limits — `feature-030`

- [x] **MATH-006 — Typed tools and question intents.** Replace the fallback with independently tested `analyze_equation`, `validate_step` and `check_solution`; reuse the provider/fake for bounded model-selected `analyze_equation` and approved Russian explanation intents. Evidence: MT09–11, MT18, fake tests and one budgeted real tool smoke. Offline implementation and fake tests passed in archived `feature-030`; the real model-selected tool and reviewed intent passed locally in `feature-037-math-tutor-question-qa` on 2026-12-29.
- [x] **MATH-007 — Limits and observations.** Bound model calls/deadlines and concurrency; record actual safe usage and defensible cost or null. Evidence: MT14, MT17. Essential session limits and privacy passed in `feature-029` and `feature-032`; offline bounds/observations passed in archived `feature-030`, and the `feature-037` live question reported bounded requests, duration and actual token usage with cost correctly `null` on 2026-12-29.

### 4a. Acceptance — `feature-033`

- [x] **MATH-009 — End-to-end acceptance.** Record PASS/FAIL/NOT_RUN with SHA, environment and evidence for MT01–20. Run Ruff, disposable-database pytest, API and browser checks, Research/Movie regression, bounded live LLM tool smoke and closed HTTPS demo. Document integration guidance and v0.1 limitations. `feature-033` archived MT01–19 PASS and transferred MT20 as NOT_RUN; `ops-022` later passed MT20 via live demo rollback/restore evidence on 2027-01-01. The historical `feature-033` ledger remains unchanged.

### 4b. Release and closure — `feature-038`

- [ ] **MATH-010 — Release and closure.** Review feature flag, gateway, quotas, budget, worker topology, API/UI version pair and rollback. Complete an approved production release and remote smoke after `feature-033` acceptance, TUI-006 (archived `ops-023`), `ops-022` readiness including MT20 evidence, and the `ops-025` deferred QA (expanded gateway QA completed in archived `ops-026`), then archive the completed change and update product status.

## Progress record

| Date | Product task | OpenSpec change / commit | Evidence | Result |
|---|---|---|---|---|
| 2026-12-26 | MATH-001 | `feature-028`, stage 1 | Base `96018a9`; local code/contract/topology inventory and exact verdict reconciliation in `tasks.md`; SymPy 1.14.0 locked; exact-rational assertion, strict OpenSpec validation and `uv run ruff check .` passed. No Math engine tests existed yet; no PostgreSQL/provider call. | Passed |
| 2026-12-26 | MATH-002 | `feature-028`, stage 2 | Offline bounded AST parser and exact rational evaluation; 7 `unittest` cases passed for valid, fractional, negative and unsafe input, plus all resource limits; targeted Ruff passed. See change `tasks.md` for commands. | Passed |
| 2026-12-26 | MATH-003 generator | `feature-028`, stage 3 | 100 fixed seeds per level and both forms per level passed; generated equations reparse to one specified integer root; learner view exposes only level/equation. 9 offline tests and targeted Ruff passed. Verdict half of MATH-003 remains open. | Partial |
| 2026-12-27 | MATH-003 verdicts | `feature-028`, stage 4 | Exact-root alternatives, wrong/unsafe/unchanged proposals, isolated signed integer completion and safe verdict shape passed 14 offline `unittest` cases; targeted Ruff passed. See change `tasks.md` for exact commands. | Passed |
| 2026-12-27 | MATH-004–005 | `feature-029`, `34de277` | Seven offline Math session/API `unittest` cases passed: token/audience/owner and lifetime bounds, concurrent revisions, 40 turns, hints/fallback, 100-session capacity, full TestClient exercise flow, 401/404/409/422/429/503, no-store and OpenAPI. Engine 14/14, Ruff and strict OpenSpec validation passed; see archived `feature-029` `tasks.md` for exact commands. No PostgreSQL, provider, browser or VPS check. | Passed for direct API gate |
| 2026-12-27 | MATH-008 gateway slice | `feature-032`, `120194f` + `c744514` + `43850fe`; archived change `tasks.md` | Tester-bound demo create/read/message routes, exact Origin, three-session cap, no-store and core access guards. Local disposable-PostgreSQL pytest: 13/13 focused tests, including a real tester row and sign-in cookie; targeted Ruff and strict OpenSpec validation passed. MATH-008 remains open for the `feature-031` React screen; medium-priority `ops-026` is still Proposed before hosted acceptance `feature-033` and release `feature-038`. No provider, browser, Neon or VPS check. | Passed for gateway local gate; product task open |
| 2026-12-28 | MATH-008 client/browser slice | `feature-031`, `57e4d8e`; archived change `tasks.md` | 53/53 Vitest checks, production TypeScript/Vite build, strict OpenSpec validation and 5/5 focused demo gateway pytest checks passed. Headless Chromium with local Vite, FastAPI and disposable PostgreSQL completed sign-in, create, wrong/equivalent step, hint, labelled fixed question fallback, solved/new exercise; API restart produced missing-session recovery. Credential markers and browser persistence were absent from the built assets. No model, Neon or VPS mutation. | Passed for local product browser gate; hosted QA/release remain open |
| 2026-12-28 | MATH-006–007 offline slice | `feature-030`; archived change `tasks.md` | Deterministic tool handlers (13 offline tests), bounded question path (27 offline tests with scripted providers), direct/demo API wiring (8 offline TestClient tests), privacy-safe log capture, demo degraded-label/429 Vitest checks (54/54 tests) and production TypeScript/Vite build passed; small happy-path and Ruff/OpenSpec validation recorded in the change `tasks.md`. Live model-selected `analyze_equation` smoke and manual QA deferred to `feature-037-math-tutor-question-qa`; no real provider, database, browser or VPS check. | Passed for offline implementation; product tasks remain open pending live QA |
| 2026-12-29 | MATH-006–007 live QA attempt and diagnosis | `feature-037`, base `164dad3`; redacted evidence in its `tasks.md` | Degraded case passed locally: `fallback`, one turn/revision, following hint `200`. The first live question returned safe fallback with no tool call. Later owner-authorized diagnostics within a 20 ₽ ceiling showed empty provider content at the 128-token cap; a temporary 512-token cap yielded real `analyze_equation` calls twice, but both continuations failed the strict JSON intent parser. Actual total provider charge remains unknown. The fix was folded into `feature-037` by owner direction. | Failed initial live tool/intent gate; later corrected candidate passed |
| 2026-12-29 | MATH-006–007 corrected live QA | Archived `feature-037` (implementation commit `0d924cc`); redacted evidence in its `tasks.md` | With a 512-token cap and JSON-object tool continuation, the direct question returned `200` `explanation`, `degraded=false`, one real `analyze_equation` call, two requests, 5,029 ms, 1049 input / 447 output tokens and cost `null`. The earlier disabled-LLM degraded/following-hint check passed. Contract/adapter tests 137/137, question service 27/27 and question API 8/8 passed offline; Ruff and OpenSpec validation passed. Actual provider charge remains unknown. | Passed local live QA for MATH-006–007; hosted acceptance remains MATH-009 |

| 2026-12-29 | MATH-009 acceptance evidence and closure | Archived `feature-033`, HEAD `34230ca`; deployed API digest `sha256:5715...36e` / revision `c6465eb`; demo manifest `fa9e549...` | Ruff clean, disposable-PostgreSQL CI `1130 passed` (run `52593586782`), closed HTTPS two-tester flow, exact-Origin/auth/audience/quota checks, live model-selected question (`2` requests, `1` tool call, `4671 ms`, `1134/583` tokens, cost `null`), isolated disabled-provider degraded case, deployed asset/log privacy scan and final release smoke `14/0`. MT01–19 PASS; MT20 NOT_RUN with live selective-release/rollback evidence explicitly transferred to `ops-022` (hard gate for `feature-038`/`MATH-010`). Integration guidance and limitations documented in `api-contract.md`. No code/spec defect found. | Acceptance package complete and archived; MT20 external gate tracked in `ops-022` |
| 2027-01-01 | MT20 selective rollback/restore evidence | `ops-022`, branch `ops-022-selective-demo-release-live-acceptance` | Restricted rollback from demo `12513212192bde4ec432620dd7a433c681fe6f96` to previous published `fa9e549b235e1e4492a4d00a44b74923f3bc218d`, then restore to `12513212192bde4ec432620dd7a433c681fe6f96`. Both manifests/page checks passed; API image ID remained `sha256:571545455d64856d931b43d3cad16008eddb4ebd11ca35981315b31e65ef936e`, Alembic `20261226_0001 (head)`, restart count `0`, readiness connected. Full command results are recorded in the active ops-022 `tasks.md`. | PASS; ops-022 archival and MATH-010 release prerequisites remain separate |

Add a row when a task passes; keep failed or deferred results visible. The [OpenSpec backlog](../../../openspec/backlog.md) controls change status.
