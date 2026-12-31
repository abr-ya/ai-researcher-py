# Math Tutor v0.1 — Product Backlog

**Status:** In progress; MATH-001-005 and MATH-008 local gate complete; `feature-031`, `feature-030`, `feature-037` and `feature-033` are archived; `feature-033` recorded closed HTTPS/live/degraded acceptance evidence and MT01-19 PASS, while MT20 remains `NOT_RUN` and is explicitly transferred to `ops-022` · **Track:** Product · **Prefix:** `MATH`. Product task labels are distinct from OpenSpec change IDs. The [vision](product-vision.md) defines learner value, [MVP scope](mvp-0.1.md) defines behavior and MT01-20 acceptance, [draft API](api-contract.md) defines proposed wire contracts, and the [development todo](mvp-0.1-todo.md) records verified progress.

The [technical UI sprint](technical-ui-sprint.md) supplies the existing React shell, invited-tester access and protected hosting. TUI-004–005 are implemented and verified offline in archived `feature-036-math-demo-model-record`; TUI-006 core acceptance is complete in archived `ops-023-math-demo-live-acceptance`, with deferred rollback/log QA in proposed `ops-025-math-demo-post-release-qa`. Expanded gateway QA is complete in archived `ops-026-math-tutor-demo-gateway-qa`. It proves infrastructure, not Math Tutor product acceptance. `ops-022` selective release live acceptance and the `ops-025` follow-up remain pending; neither blocks local API/browser implementation or the supervised local pilot, but both must be resolved before the hosted product release.

The separate [v0.2 learner UX backlog](mvp-0.2-learner-ux-backlog.md) owns UX-001-009. Local UX work in archived `feature-039-math-tutor-learner-ux` is complete: the learner interface, offline component/build/asset/viewport checks and the owner-approved local-frontend two-tester flow through the hosted VPS gateway (UX-007) passed. Frontend development and local checks proceeded while v0.1 release/DevOps work remains pending; v0.1 closure is required before a follow-up v0.2 hosted release change publishes it. This work does not change v0.1 acceptance or add durable progress/accounts. Earlier fraction and percentage curriculum ideas remain deferred pending a later version decision.

## Product decisions

- Use a bounded parser that builds trusted SymPy Integer/Rational values from validated tokens. The engine alone decides mathematical equivalence and completion. No arbitrary learner expression reaches `sympify`, `parse_expr` or executable code.
- Provide three narrowly scoped, typed, model-callable Math tools. The real question path must demonstrate model-selected `analyze_equation`; `validate_step` and `check_solution` are independently verified deterministic handlers. The model never judges correctness or supplies learner-facing raw text.
- Preserve the three proposed public session operations. Reuse the hosted `demo/` SPA and gateway for protected Math adapters; add no separate frontend or browser API key.
- Start with a bounded in-memory session store only if the serving topology is one worker and one replica. A shared store needs a separate approved change. Keep the product disabled by default.
- Keep Research and Movie contracts unchanged. Use existing `feature-028`-`038` OpenSpec slices, one active change at a time; do not revive the removed `add-math-tutor-mvp` draft.

These decisions amend the earlier Fraction/text-intent plan. Record their normative details in the MVP/API documents and the relevant OpenSpec delta before implementation. A CAP identifier can be assigned separately; it does not block MATH-001.

Use the [development todo](mvp-0.1-todo.md) for product progress and the active OpenSpec `tasks.md` for detailed implementation steps. This backlog, [mvp-0.1.md](mvp-0.1.md) and the [OpenSpec backlog](../../../openspec/backlog.md) remain authoritative for scope, acceptance and change status.

## Development tasks

Estimates are rough focused engineering hours from planning, excluding approvals, CI waiting, provider access, VPS work and any persistence dependency. Re-estimate after MATH-001; they are not a release date.

| ID | Outcome | Depends on | OpenSpec slice | Exit evidence | Hours |
|---|---|---|---|---|---:|
| MATH-001 | Read-only preflight: current SHA, active slot, contracts, provider/tool API, demo auth/gateway, worker topology, test baseline and reusable parts | — | `feature-028` preflight | Recorded facts, gaps and agreed contract amendments | 1–2 |
| MATH-002 | Safe parser and exact SymPy arithmetic | 001 | `feature-028` | MT04–07; grammar, injection and size limits | 2–3 |
| MATH-003 | Exercise generator, equivalent-step and completion verdicts | 002 | `feature-028` | MT01–07; seeded cases, alternate paths, no answer leakage | 1–2 |
| MATH-004 | Bounded sessions, owner/audience, revision and hint policy | 003 | `feature-029` | MT08, MT12–13, MT19; token, expiry, concurrency and fallback | 2–3 |
| MATH-005 | Three public API operations, DTOs and errors | 004 | `feature-029` | Offline create → incorrect/accepted step → hint → solved; OpenAPI | 1–2 |
| MATH-006 | Replace the fixed question fallback with three typed tools, bounded question intents and provider/fake integration | 005, browser pilot | `feature-030` | MT09–11, MT18; direct tool tests, fake and authorized real tool smoke | 2–4 |
| MATH-007 | Model rate/concurrency bounds, safe usage and cost observations; essential session limits begin in 029 | 005–006 | `feature-030` | MT14, MT17; actual values or null, no private text | 1–2 |
| MATH-008 | Authenticated demo adapters and React exercise screen for steps, hints and labelled question fallback | 005, technical UI sprint | `feature-032` gateway; `feature-031` client | MT16, MT19; two-tester isolation, per-tester creation limit, browser recovery, no key/root exposure | 2–4 |
| MATH-009 | Integration guide, regression and product acceptance | 007-008 | `feature-033` | Archived: MT01–19 PASS; MT20 NOT_RUN transferred to `ops-022`; integration guide and limitations documented | 2-3 |
| MATH-010 | Release readiness, controlled rollout and closure | 009, TUI-006 (archived `ops-023`), `ops-022` (including MT20), `ops-025` QA | `feature-038` | Approved release, API digest/UI SHA, HTTPS smoke, rollback and archive | 1-2 |

**Planning total:** 15–27 focused hours, subject to MATH-001 findings. A missing provider capability, shared store, or host change is a separately scoped dependency, not an implicit addition to these estimates.

## Delivery order and gates

1. **Preflight:** MATH-001 is complete in archived `feature-028`, with current contracts and topology recorded.
2. **Offline engine:** Archived `feature-028` delivered MATH-002–003 and independent parser/engine tests. No API, model or live deployment was needed for this gate.
3. **Usable API:** Archived `feature-029` delivered MATH-004–005. A client can create an exercise, submit wrong/equivalent/final steps, request two hints, and receive a clearly labelled fixed fallback for a free question through curl/Swagger with the LLM disabled. The 4–5 focused-hour target covered this backend slice only; browser and hosted release remain separate gates.
4. **Protected browser pilot:** `feature-032` adds tester-bound demo adapters first; `feature-031` then adds the exercise flow to the existing React page. A signed-in local/dev tester can create an exercise, check steps, request hints and see the honest question fallback. This pilot does not claim model tutoring or hosted release acceptance.
5. **Pedagogical tools:** `feature-030` delivers MATH-006-007 after the browser pilot, replacing the question fallback with bounded model-assisted intents. Verify deterministic tool handlers, fake tool calling and one small offline happy path; the budgeted real model-selected question tool call and manual acceptance checks are tracked in `feature-037-math-tutor-question-qa`.
6. **Acceptance:** `feature-033-math-tutor-acceptance` (archived) delivered the MATH-009 acceptance evidence package after completed gateway QA (`ops-026`) and the earlier product slices: MT01–19 PASS with redacted evidence, authorized closed HTTPS/live/degraded checks, Research/Movie regression, bounded live question and integration guidance. MT20 remains `NOT_RUN` and its live selective-release/rollback/restore evidence is explicitly transferred to `ops-022`.
7. **Release:** `feature-038-math-tutor-demo-release` delivers MATH-010 after `feature-033` acceptance, TUI-006 (archived `ops-023`), `ops-022` (including MT20 evidence) and the `ops-025` deferred QA evidence. Verify API/demo compatibility, controlled enablement, remote HTTPS smoke, recovery/rollback and closure.

Promote one OpenSpec row at a time. Each change has its own proposal, design, spec delta, tasks, tests, verification and archive. The [OpenSpec backlog](../../../openspec/backlog.md) controls change status; this product backlog does not mark implementation complete.
