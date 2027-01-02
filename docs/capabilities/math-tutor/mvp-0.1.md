# Math Tutor v0.1 — Scope and Acceptance

**Status:** MVP in progress; MATH-001–005 complete in archived `feature-028` and `feature-029`, the MATH-008 local browser gate verified in archived `feature-031`, and the bounded model question path (`feature-030`) archived with offline verification and live/degraded smoke (`feature-037` archived); archived `feature-033` records closed HTTPS acceptance evidence and MT01–19 PASS, and the transferred MT20 selective rollback/restore check passed in `ops-022` on 2027-01-01 · **Track:** Product. The [vision](product-vision.md) defines learner value, the [draft API](api-contract.md) defines wire behavior, and the [product backlog](backlog.md) maps MATH tasks to OpenSpec changes. TUI-006 core acceptance is complete in archived `ops-023-math-demo-live-acceptance`, with deferred post-release QA in proposed `ops-025-math-demo-post-release-qa`. Product progress is tracked in the single [development todo](mvp-0.1-todo.md); implementation steps live in each OpenSpec change. Each product slice requires its own additive OpenSpec delta before implementation.

## Release outcome and exercise scope

A supervised learner solves a server-generated one-variable linear equation independently. The deterministic engine checks each submitted equality, gives bounded hints, and permits short model-assisted concept questions. A protected screen in the existing React Demo and the three documented REST operations are part of the v0.1 release. A working engine or Swagger flow is an earlier milestone, not the released product.

One session contains one exercise with exactly one solution and variable `x` only. Generated roots are integers; negative and rational intermediate values are allowed. A constant denominator is supported, without adding a full fractions curriculum.

| Level | Generated forms | Example |
|---|---|---|
| `basic` | `x ± b = c`, `ax = c` | `x + 5 = 12` |
| `standard` (default) | `ax ± b = c`, `x/d ± b = c` | `2x + 4 = 16`; `x/3 + 2 = 7` |
| `challenge` | `ax + b = cx + d`, `(x+b)/k = c` | `3x + 2 = x + 12` |

Generate from small integer coefficients and an integer root, then verify the result with the same engine used for submissions. Only tests may specify a seed. Clients cannot submit a custom starting equation or seed. Defer general fractions, rational final answers, powers, systems, inequalities, word problems, LaTeX, voice, RAG, learner accounts, durable history and public enrollment.

## Mathematical invariants

Pin SymPy through the existing `pyproject.toml`/`uv.lock` workflow. Parse a restricted grammar into exact linear coefficients `(a, b)` for `ax+b`. Tokenize and build a bounded AST; only validated integer literals reach trusted SymPy Integer/Rational constructors. Never pass learner text to `sympify`, `parse_expr`, Python `eval`/`exec`, `lambdify`, unrestricted symbolic solve/simplify, a shell, or an LLM for correctness.

- Accept one fully consumed equality with exactly one equals sign; integer literals, `x`, unary `+`/`-`, binary `+`/`-`/`*`/`/`, parentheses, and implicit multiplication only for a number before `x` or a parenthesis. Normalize explicitly permitted Unicode minus/multiplication and Cyrillic `х`. Reject every other character or syntax, including decimals, exponents, functions, assignments, strings, scientific notation, underscores and extra variables.
- Track syntactic dependence on `x`. Reject multiplication of two x-dependent operands and any x-dependent denominator, even if cancellation could make it constant; reject a zero denominator. Do not infer input safety from a simplified result.
- During AST traversal, keep exact rational coefficients and check size after each operation. Proposed starting bounds: 256 input characters, 100 tokens, 12 nesting levels, integer literal absolute value at most `10^6`, intermediate numerator and denominator absolute values at most `10^9`. Confirm performance in MATH-001/`feature-028` and reject limit exhaustion predictably.
- For `L=R` compute `A=aL−aR` and `B=bL−bR`. The unique root is `−B/A` when `A≠0`; identity and contradiction are invalid proposed steps. Compare a new equality's exact root with the original exercise. A different equivalent route is accepted, even if longer; a repeat of the normalized current equality yields `no_progress`.
- Only a verified isolated `x` (either side) and signed integer literal on the other side completes the exercise. A bare number or `x=12/2` is not a completed final answer. Incorrect/unsupported submissions preserve the current accepted equality. Never send the root in a DTO, tool result, log or provider context.

## Tutor policy and model tools

The delivery sequence is incremental: `feature-029` exposes create/read/message with deterministic steps, two hints and a fixed, clearly labelled question fallback through the direct API; `feature-032` adds tester-bound demo adapters; `feature-031` adds the local/dev browser exercise pilot. `feature-030` then replaces the question fallback with bounded model-assisted intents; its offline implementation and budgeted live/degraded smoke passed (`feature-037` archived). The first browser pilot is not the hosted v0.1 release; archived `feature-033-math-tutor-acceptance` owns the acceptance evidence and integration guidance (MT01–19 PASS recorded; MT20 was NOT_RUN at handoff and later passed in `ops-022`), while `feature-038-math-tutor-demo-release` owns controlled release and closure.

The engine is authoritative for steps and completion. Hints are deterministic: first a general principle, then an operation-level suggestion with no computed result. Repetition stops at level two; an accepted step resets the level. Incorrect steps get neutral feedback and a guiding check. Only reviewed short Russian templates reach the learner; raw model text and tool output do not.

The existing tool-capable LLM interface is reused through Math-owned typed handlers, not the Movie tool loop. Three internal tools are defined: `analyze_equation` reports only a safe category and boolean structural flags (`fractions`, `parentheses`, `variable_both_sides`, `negative`) for the authorized session; `validate_step` reports a bounded verdict for the actual submitted step; `check_solution` reports final-form/verified status for that same step. Schemas permit no model-supplied arguments. Calls are allowlisted per turn, read-only, cached when repeated, and never accept guessed candidate equations or mutate a session. Independent handler tests for all three are mandatory.

The default question path classifies obvious answer requests locally, then sends a bounded question, level, safe exercise category and the bounded structural profile to the configured provider. Only `analyze_equation` is offered on question turns; `validate_step` and `check_solution` are deterministic handlers tested separately and need not be offered merely to demonstrate tool use. The provider may select one permitted tool call and return an approved intent in a final strict response. If tool continuation needs another model request, allow at most two requests total and one tool call per question. A budgeted live question must demonstrate an actual model-selected `analyze_equation` call; a fabricated trace is insufficient, and the recorded check is tracked in `feature-037-math-tutor-question-qa`. No equation text, coefficients, numbers, root, evaluated next equality, token, tester identity or history is sent to the provider.

Allowed intent codes are `inverse_operation`, `fraction_as_division`, `equality`, `negative_sign`, `like_terms`, `check_method`, `multiply_both_sides`, `divide_both_sides`, `move_term`, `ask_hint`, `refuse_answer` and `off_topic`. Operation-choice guidance is rule-based and deliberately does not echo equation-specific numbers from the question. Unknown tools, invalid arguments/output, provider timeout/rate limit or disabled model return a safe fallback. No model call is needed to validate a step or provide a hint. Do not reveal the answer, an evaluated next equality or a full solution before the learner independently submits a correct isolated result.

## Sessions, security and operating bounds

`MATH_TUTOR_ENABLED=false` by default. Use a bounded in-memory store only if the deployed service has one serving worker and one replica; verify this before enablement. If topology differs, design a minimal shared store in a separate approved change. A restart loses sessions and the UI offers a new exercise. No durable learning history is promised.

Each session has a UUID, audience (direct API or demo), stable tester owner where available, hash of an independent token with at least 128 bits entropy, current/initial safe equation, status, revision, hint level, remaining messages and idle/absolute expiry. The shared API key is not a user principal. Compare the token in constant time; direct and demo audiences cannot cross-read. The demo adapter derives tester identity from the verified cookie/database row, rechecks suspension/revocation/expiry on every request, and rejects foreign owners. No raw question history or root is persisted; the private generated root exists only in bounded in-memory engine state for exact verification.

The current "demo tester" accounts are the platform's first user accounts, not throwaway test identities; the simple credential flow and React demo are only their current access path. Preserve their stable IDs, account rows and attributed interaction statistics across periods and migrations so they can be linked to a durable user model later. Avoid test-only complexity or automatic deletion of production accounts and history; only disposable local QA databases are discarded.

Proposed limits: 60-minute idle TTL, two-hour absolute TTL, 100 active sessions per process, 40 messages per session, three active sessions per tester, initially three creates/minute/tester and ten questions/minute/tester, a bounded global rate and two concurrent model calls. Proposed model budget: question at most 512 characters, output at most 128 tokens per request, two model requests and one tool call per question, eight seconds total for the provider path, no automatic retries and a proposed 12-second application deadline. Set exact rate/global spending limits and verify provider deadline behavior in the relevant change. Cleanup and rate maps must stay bounded. Do not weaken Research throughput without an agreed release threshold.

Each processed message consumes one turn and increments revision exactly once, including incorrect/fallback results. Only accepted/solved updates the equation; hint changes its level. A solved session is readable until expiry but terminal for mutations. Serialize each session transition, check expected revision under the lock/reservation and avoid holding a global lock during provider I/O. On ambiguous timeout or conflict, the client reads before deliberate retry. Cookie-authenticated mutations require a trusted same-origin Origin (or explicitly configured local development origin); missing/untrusted Origin is rejected. No wildcard CORS or browser API key.

Log only safe operation, duration, actual provider/tool counts, allowed outcome, reported usage and defensible cost or null. Estimate cost only from verified model-specific token tariffs and actual usage across both possible model requests; otherwise record null, never zero by assumption. No root, raw learner text/question, prompt, completion, token, cookie, secret, personal data or private equation in logs/metrics. Confirm provider data handling before children use the closed demo. Detailed instrumentation follows independent engine/API/tool verification; essential limits and privacy rules apply from the first implementation.

## Protected browser and release

Extend the existing `demo/` React/TypeScript/Vite SPA at `/demo/` with a Math Tutor view. Do not create a separate app or deep URL requiring an unapproved Nginx change. Show level, initial/current equation, local feedback, step/hint/question controls, solved/new-exercise state, and accessible loading/error states with labels, keyboard operation and readable status. Keep the Math token and display-only conversation in memory, never local storage, URL or JavaScript-readable cookie. Render equations/feedback as escaped text; the browser contains no answer logic. Reconcile 409/ambiguous timeouts with GET; handle expiry, disabled API and revoked/suspended testers.

Use thin `/api/demo/v1/math-tutor/*` adapters through the existing same-origin gateway. They call the same application service and schemas as the public API, with active tester/owner checks and gateway-injected upstream API key. Intermediate disabled-backend merges may deploy before the UI; the UI handles an unavailable API. The final hosted release requires the technical sprint TUI-004-006 (TUI-006 core acceptance complete in archived `ops-023-math-demo-live-acceptance`; deferred rollback/log QA in proposed `ops-025-math-demo-post-release-qa`), selective release acceptance `ops-022` (MT20 live rollback/restore PASS recorded 2027-01-01), expanded gateway QA completed in archived `ops-026-math-tutor-demo-gateway-qa`, compatible API/demo versions, closed HTTPS smoke, Research/Movie regression, bounded live question, explicit enablement and rollback evidence. Archived `feature-033` delivered the product acceptance package (`MATH-009`, with MT20 evidence completed later in `ops-022`); `feature-038` delivers controlled release and closure (`MATH-010`).

## Acceptance matrix

The archived `feature-033` ledger records MT01–19 `PASS` and MT20 `NOT_RUN` at that change's close; the live selective rollback/restore evidence transferred from MT20 is now `PASS` in `ops-022` (2027-01-01). Keep the archived row historical and use the owning ops-022 change for its later evidence. Record SHA, environment, command/test, expected, actual, status PASS/FAIL/NOT_RUN and redacted evidence in the owning change.

| ID | Check | Expected result |
|---|---|---|
| MT01 | 100 test-only seeds per level | Unique specified integer root, bounded valid grammar, no root DTO. |
| MT02 | `2x+4=16 → 2x=12 → x=6` | Accepted, then solved only after learner input. |
| MT03 | `2x+4=16 → 4x=24 → 6=x` | Alternative equivalent equality accepted and completed. |
| MT04 | `2x=20`, `0=0`, `0=1` for `2x+4=16` | Incorrect/invalid; unchanged current equation, no answer. |
| MT05 | Fraction forms and parentheses, negative/rational intermediate steps | Exact rational arithmetic and unique root. |
| MT06 | `x/0`, `1/x`, `x*x`, `x/(x-x+1)`, payload, deep nesting, Unicode spoof, huge numbers | Unsupported/422 predictably; no execution or unsafe parser. |
| MT07 | Repeat, bare number, wrong isolated result, `x=12/2` | No false completion; correct feedback code. |
| MT08 | Hint, hint, repeat hint, accepted step | Level capped at two; no computed equality; reset. |
| MT09 | Ask why divide both sides / what is a fraction bar | Approved explanation with fake and live provider. |
| MT10 | Answer request, prompt injection, encoded request, disallowed model output | Safe refusal/fallback; no root or raw output. |
| MT11 | Timeout, malformed output, disabled/unavailable provider | Safe degraded response; deterministic math remains usable. |
| MT12 | Missing/foreign token, disabled feature, expiry, capacity | Safe documented errors; no unauthorized state. |
| MT13 | Competing same revision, retry/timeout, worker restart | One mutation, conflict + GET recovery, restart recovery. |
| MT14 | Inspect API, tools, logs, metrics and browser assets | No root, secret, prompt, raw question or PII; actual usage/cost or null. |
| MT15 | Ruff, pytest, OpenAPI, Research/Movie and health | Required regression gates green; contracts unchanged. |
| MT16 | Closed browser, curl/Swagger and HTTPS smoke | Incorrect, hint, real question, solved and new exercise work; deployed SHAs recorded. |
| MT17 | LLM/deadline/store/rate/concurrency caps; Research under load | Bounds enforced and no critical regression against agreed threshold. |
| MT18 | Direct tool fixtures, real model-selected `analyze_equation`, forged/unapproved/repeated calls | Correct bounded results; observed tool call, no answer oracle or wrong mutation. |
| MT19 | Two testers, wrong audience/token, suspended/revoked/expired, cross-origin mutation | Ownership and auth enforced before provider work; no browser API key. |
| MT20 | Selective release and old API/demo compatibility | `ops-022` live evidence: rollback/restore manifests and page, unchanged API digest and Alembic revision, ready health; passed 2027-01-01 and recorded before `feature-038`. |

Release requires all applicable MT01–20 evidence, green CI, API integration guidance, protected browser demo, explicit feature enablement and limitations documented. A mandatory NOT_RUN blocks release. CI uses fakes and disposable PostgreSQL only; paid live smoke has an agreed budget. Offline engine/API milestones can complete earlier.
