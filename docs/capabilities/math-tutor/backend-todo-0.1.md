# Math Tutor MVP 0.1 — Backend Implementation Todo

**Scope:** Linear Equations backend slice (MATH-001–007) · **Status:** Proposed implementation annex · **Estimate:** 10–18 focused engineering hours

This is the detailed implementation annex to the canonical [Math Tutor v0.1 development todo](mvp-0.1-todo.md) and [product backlog](backlog.md). It expands the backend stages delivered by `feature-028`–`feature-030`; the [MVP scope and acceptance](mvp-0.1.md) defines behavior and MT01–20, the [draft API](api-contract.md) defines proposed wire behavior, and the repository [OpenSpec backlog](../../../openspec/backlog.md) controls change status. If this checklist and those documents disagree, the canonical docs and OpenSpec win.

The technical UI sprint is complete (TUI-001–006 in archived `feature-034`–`feature-036` and `ops-023`), and `ops-022`/`ops-025` follow-ups do not block offline engine work. `feature-028` is the active OpenSpec product change for MATH-001–003; its plan fixes the grammar and engine bounds before implementation. Error mappings (for example 403/409/410), rates, global limits and session-store details belong to the relevant later OpenSpec proposals. Estimates are focused engineering hours excluding preparation, approvals, CI waiting, provider access, extended observability, UI and release; re-estimate after MATH-001.

## 0. Preflight prerequisite — MATH-001 (1–2 h, first implementation task of `feature-028`)

- [x] Record the current base SHA, active OpenSpec slot, canonical contracts, actual provider/tool API, demo tester/gateway behavior, worker topology, test baseline and reusable parts/gaps.
- [x] Confirm the bounded grammar, coefficient limits, engine verdict vocabulary and first change scope; record the contract amendment before coding. Session/error policy remains for `feature-029`.

## 1. Math Engine — 3–5 h (MATH-002–003, `feature-028`)

Goal: deterministic mathematical core independent of the LLM.

- [ ] Add SymPy through the existing `pyproject.toml`/`uv.lock` workflow.
- [ ] Implement a bounded AST tokenizer/parser for single-variable linear equalities over `x`: integer literals, unary `+`/`-`, binary `+`/`-`/`*`/`/`, parentheses, implicit multiplication only for a number before `x` or a parenthesis, and constant denominators such as `x/3`, `x/3 + 2 = 7` or `(x + b)/k = c`; normalize explicitly permitted Unicode minus/multiplication and Cyrillic `х`. Reject unsupported or unsafe input (decimals, exponents, functions, assignments, extra variables, multiplication of x-dependent operands, x-dependent or zero denominators, oversized/deep input) and never pass learner text to `sympify`, `parse_expr`, `eval`/`exec` or a model.
- [ ] Track syntactic dependence on `x`, evaluate with exact `Integer`/`Rational` arithmetic and enforce the agreed input/token/nesting/literal/intermediate bounds during traversal.
- [ ] Generate exercises at `basic`, `standard` and `challenge` difficulty from small integer coefficients and a known integer root; only tests may specify a seed, and clients cannot submit a custom equation.
- [ ] Validate whether a submitted equality is equivalent to the original exercise; accept alternative valid paths, reject incorrect, invalid and unchanged (`no_progress`) steps with the agreed feedback codes, and compare exact roots rather than trusting simplification.
- [ ] Complete the exercise only for a verified isolated `x` (either side) with a signed integer literal; reject bare numbers and non-final forms such as `x=12/2`, and preserve the current accepted equality on rejected submissions.
- [ ] Add independent unit tests for normal, fractional, negative and invalid inputs, parser safety, bounded execution and no answer leakage, covering MT01–07.

Example test fixture:

| Original equation | Student submission | Expected result |
|---|---|---|
| 2x + 4 = 16 | 2x = 12 | Accepted |
| 2x + 4 = 16 | 2x = 20 | Incorrect |
| 2x + 4 = 16 | 4x = 24 | Accepted alternative step |
| 2x + 4 = 16 | x = 6 | Solved |

**Exit gate:** run the engine independently and obtain correct results without any model, database, API or browser call.

## 2. Backend API — 3–5 h (MATH-004–005, `feature-029`)

Goal: expose the engine as a reusable REST API within the existing FastAPI application, disabled by default (`MATH_TUTOR_ENABLED=false`).

### Three logical API operations

Exact paths, schemas and errors follow the [draft API contract](api-contract.md).

| Operation | Input | Result |
|---|---|---|
| `POST` | `{"level":"<level>"}` where level is `basic`, `standard` or `challenge` | New session, generated exercise and initial state; independent session token returned once |
| `GET` | Authorized session identifier and token | Current safe snapshot: equation, status, revision and latest feedback |
| `POST` | Authorized session, `expected_revision` and action: `step`, `hint` or `question` | Updated session snapshot and safe feedback |

The third operation supports three actions rather than a separate endpoint per type. Demo `/api/demo/v1/math-tutor/*` adapters belong to `feature-032` and remain thin adapters over the same service.

### Tasks

- [ ] Implement bounded session state: audience/owner, initial/current safe equation, status, revision, hint level, remaining messages, idle/absolute expiry and token hash; keep the shared API key as a gate, not a learner principal.
- [ ] Add an independent cryptographically random session token (at least 128 bits, returned once, hash stored, constant-time comparison) with audience/tester ownership, expiry, revision conflict protection and safe recovery; use a bounded in-memory store only if topology is one worker and one replica, otherwise settle a shared store in a separate approved change.
- [ ] Add the three logical API operations with validated request/response schemas, exact proposed routes, `Cache-Control: no-store`, unknown-field rejection and OpenAPI documentation; settle 403/409/410/429 mappings in the change.
- [ ] Connect exercise creation and step validation to Math Engine; enforce deterministic two-level hints and reviewed Russian feedback templates without revealing the root, an evaluated next equality or raw model output.
- [ ] Handle invalid/oversized input, incorrect/unsupported/no-progress steps, expired or unknown sessions, foreign owners/tokens, stale revisions and unauthorized access without answer, credential or internal-detail leakage.
- [ ] Verify the full exercise flow through Swagger/curl with the LLM disabled: create, submit wrong step, request hint, submit correct step, read session, solve; confirm Research/Movie/health behavior is unchanged.

**Exit gate:** a developer completes a generated exercise through curl/Swagger with the LLM disabled; state, errors and lifetimes remain bounded and safe.

## 3. AI Tutor — 2–4 h (MATH-006, `feature-030`)

Goal: integrate the existing tool-capable LLM adapter/provider so the learner can ask bounded questions and receive safe guidance. `feature-030` also covers MATH-007 operating bounds and observations below.

### Three typed domain tools

| Tool | Purpose |
|---|---|
| `analyze_equation` | Return safe pedagogical shape/operation categories for the current authorized equation |
| `validate_step` | Return the deterministic verdict for the student's actual submitted equality |
| `check_solution` | Return whether the student's actual final submission is valid and complete |

Tools operate on server-bound context, accept no model-supplied arguments, never return the private root or mutate a session, and are cached when repeated. The deterministic Math Engine verdict remains mandatory regardless of model tool selection.

### Tasks

- [ ] Implement and independently test each typed tool handler; confirm actual session and step are server context.
- [ ] Reuse the existing tool-capable model provider/fake and supported tool-calling mechanism; avoid a new provider, agent framework or Movie tool loop.
- [ ] Define bounded tutor instructions and an allowlist of approved explanation intents (`inverse_operation`, `fraction_as_division`, `equality`, `negative_sign`, `like_terms`, `check_method`, `ask_hint`, `refuse_answer`, `off_topic`).
- [ ] Support short questions about the current exercise, mathematical rules and permitted hints; classify obvious answer requests locally, send bounded context, offer only `analyze_equation` on question turns and allow at most two model requests/one tool call per question.
- [ ] Demonstrate a genuine model-selected `analyze_equation` call on a budgeted live question; do not fabricate a trace, and retain deterministic step/solution checks without requiring paid model calls on every step.
- [ ] Enforce pedagogical limits: no final answer or evaluated next equation before the learner's verified submission; two progressive hint levels, one actionable hint at a time; reviewed templates only.
- [ ] Validate tool arguments/output and return safe fallback/templates on timeout, rate limit, malformed output, disabled provider or provider outage; keep deterministic math usable.
- [ ] Verify real and mocked model calls, in-scope questions, answer requests, prompt injection/encoded requests and forged/unapproved/repeated tool calls covering MT09–11 and MT18.

**Exit gate:** a real model-assisted tutoring flow works through the existing API and records actual model-selected tool evidence; correctness remains determined by Math Engine.

## 4. Operating bounds and observations — 1–2 h (MATH-007, `feature-030`)

Goal: keep the backend safe and observable from the first implementation while deferring extended telemetry.

- [ ] Bound sessions, per-owner/global rates, provider requests/deadlines, concurrency and cleanup maps; verify Research latency/throughput is not weakened without an agreed threshold.
- [ ] Record safe operation/outcome/duration, actual provider/tool counts, reported usage and defensible cost or `null`; estimate cost only from verified model-specific tariffs and actual usage across both possible model requests.
- [ ] Keep logs/metrics free of roots, raw learner text, questions, prompts, completions, tokens, cookies, secrets, PII and private equations; verify MT14 and MT17.

**Exit gate:** limits and privacy behavior are verified with tests and no answer/credential leakage.

## Effort and delivery order

| Stage | Estimate | Verify before continuing |
|---|---:|---|
| Preflight — MATH-001 | 1–2 h | Recorded facts and agreed scope/contracts |
| Math Engine — MATH-002–003 | 3–5 h | Independent mathematical tests |
| Backend API — MATH-004–005 | 3–5 h | Swagger/curl exercise session with LLM disabled |
| AI Tutor — MATH-006 | 2–4 h | Actual model question and tool invocation |
| Operating bounds — MATH-007 | 1–2 h | Bounded limits, privacy and usage/cost tests |
| **Backend total** | **10–18 h** | **MATH-001–007 functional slice** |

Follow the existing single-active-change OpenSpec workflow: `feature-028` covers MATH-001–003, `feature-029` covers MATH-004–005, and `feature-030` covers MATH-006–007. After the backend slice, continue with MATH-008 (authenticated React Demo) and MATH-009–010 (integration, acceptance and release) as defined in the [development todo](mvp-0.1-todo.md), [product backlog](backlog.md) and [OpenSpec backlog](../../../openspec/backlog.md); the full planning total for MATH-001–010 is 15–27 h.

Essential security, limits and privacy apply from the first implementation; extended telemetry follows functional verification. `ops-022`/`ops-025` follow-ups and TUI-006 deferred QA do not block backend start but must be resolved before the hosted product release.

All checkboxes are deliberately unchecked until implementation evidence is available.
