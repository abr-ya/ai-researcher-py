# Design

## Context

See `proposal.md` for motivation. Today a `question` message returns a fixed
degraded fallback inside `MathTutorSessions.message()`
(`app/services/math_tutor_sessions.py:183`), the store is process-local app
state, and the message route delegates everything to it. The provider-neutral
LLM contract with tool declarations, correlated continuation and a scripted
offline fake already exists (`app/core/llm*.py`,
`openspec/specs/llm-provider/spec.md`), and `movie_tool_execution.py` shows the
established pattern for bounded server-controlled tool execution and safe
observations. The browser pilot (`feature-031`) renders `last_feedback`
generically and labels only the `fallback` code specially
(`demo/src/MathExercise.tsx:175`).

Constraints that shape the design: the engine stays the only mathematical
authority; a session record lock must never be held across provider I/O; no
schema change (observations are logs, not rows); Math routes already require
`MATH_TUTOR_ENABLED` and the existing API key/demo cookie gates; the three
public operations and the error envelope do not change.

## Goals / Non-Goals

**Goals:**

- One change-sized backend slice: typed tool handlers, the bounded question
  path, operating bounds and privacy-safe observations, plus the minimal
  client label adjustment.
- All new behavior verifiable offline through the existing fake provider and
  `unittest`/pytest plus one small happy-path check; the budgeted live smoke
  and manual QA are a separate gate in `feature-037-math-tutor-question-qa`.

**Non-Goals (design-level):**

- No new settings/env vars: budgets are module constants; provider access
  reuses the existing LLM settings (`LLM_*`) and their fail-closed validation.
- No database table, migration, trace field or history endpoint for Math
  questions; observations are bounded structured log lines only.
- No reuse of the Movie tool loop: Math owns its handlers and loop, per the
  product decision in `docs/capabilities/math-tutor/backlog.md`.

## Decisions

### D1. Two new service modules, one deterministic and one provider-bound

- `app/services/math_tutor_tools.py` — the three `LLMToolDefinition`s with
  strict empty-object schemas (`{}` only; missing, malformed, non-object or
  non-empty arguments are rejected before execution) and their deterministic
  handlers over engine data: `analyze_equation` returns only a fixed safe
  shape/operation category vocabulary (`one_step_add_sub`,
  `one_step_mul_div`, `two_step`, `variable_both_sides`,
  `grouped_fraction`, `fraction_term`, `other_linear`), `validate_step` only
  a bounded verdict code and `check_solution` only final-form/verified
  booleans. No result includes the equation's coefficients, root, an accepted
  or evaluated next equality or a full solution. Pure functions of (session
  context, submitted step); no provider, no store, no mutation; forged or
  unapproved calls execute no handler.
- `app/services/math_tutor_questions.py` — local answer-request classification,
  the at-most-two-request provider loop with only `analyze_equation` declared,
  strict intent parsing, reviewed Russian template mapping, budgets, the
  concurrency/rate admission, and safe observation logging.

  Rationale: handler tests must be independent of the provider (MVP §Tutor
  policy); splitting keeps the deterministic half free of any I/O. Alternative
  rejected: one module mixing both, which couples handler tests to provider
  fixtures.

### D2. Reserve-then-apply for question turns; provider I/O outside all locks

`MathTutorSessions` grows three operations and no longer handles `question`
inside `message()` (step and hint remain there):

1. `begin_question(...)` — authorization, expiry, revision and message-budget
   checks under the record lock, then marks an in-flight question reservation
   (a per-record flag with the reserved revision) and returns the safe context
   (level, current equality shape, remaining messages). The caller keeps the
   bounded question text only in local scope; it is never stored on the record.
2. `cancel_question(...)` — clears the reservation under the record lock
   without incrementing revision or consuming a turn. It is used when
   provider admission is rejected before any provider work (the 429
   question-rate limit), so a rejected question never leaves the session stuck
   in a 409 conflict state.
3. `complete_question(...)` — applies the resulting feedback under the record
   lock (including raising `hint_level` up to its cap for an `ask_hint`
   intent), increments revision once, consumes one turn and clears the
   reservation.

A competing mutation on a reserved session answers 409 (the published
"concurrent in-flight mutation" case). Once a reservation is admitted, the
question path always calls `complete_question` via `try/finally`, including
the degraded fallback, so accounting holds; a failed provider path still
consumes one turn. A rejected admission calls `cancel_question` instead and
returns 429 without consuming a turn. If the process dies mid-question the
reservation is lost with the session — consistent with the existing
restart-loses-sessions behavior.
Alternative rejected: holding the record lock across the provider call —
explicitly forbidden by the MVP scope.

### D3. Process-wide admission in app state; provider client per question

`app/main.py` adds `application.state.math_tutor_questions`, a small
`MathTutorQuestions` object owning: a `Semaphore(2)` for concurrent model
calls, bounded per-tester and global sliding-window rate maps, and a provider
factory. After authorization/revision/turn checks and local classification,
each provider-bound question checks its rate admission; a rejected rate calls
`cancel_question` (no turn or revision consumed) and maps to 429. Local
classifier refusals and the disabled-provider degraded path make no provider
admission and complete normally. An admitted question acquires the semaphore
with a timeout bounded by the remaining application deadline; if it cannot be
acquired, the question completes with the degraded fallback without starting a
provider call. For each provider request it opens a short-lived provider via
`create_llm_provider(effective_settings)` where `effective_settings` overrides
`llm_timeout_seconds` with the remaining provider budget and
`llm_max_output_tokens` with `MAX_OUTPUT_TOKENS` (the same `model_copy`
technique as `demo_model_smoke.py`). Rate maps are pruned on every check and
capped in size, mirroring the bounded-cleanup rule. The rate check runs only
after authorization/expiry/revision/turn validation, so an unknown token,
stale revision or unauthorized caller cannot consume rate budget.
Alternative rejected: request-scoped dependency as sole owner — it cannot
enforce process-wide concurrency/rate state.

### D4. Constants for every bound (no new configuration)

`math_tutor_questions.py` constants: `MAX_MODEL_REQUESTS = 2`,
`MAX_TOOL_CALLS_PER_QUESTION = 1`, `MAX_OUTPUT_TOKENS = 128`,
`PROVIDER_PATH_DEADLINE_SECONDS = 8.0`,
`APPLICATION_DEADLINE_SECONDS = 12.0`, `QUESTIONS_PER_MINUTE_PER_TESTER = 10`,
`GLOBAL_QUESTIONS_PER_MINUTE = 30` (3× the per-tester bound; sized for the
closed two-tester demo plus headroom, revisitable as a one-line constant),
`MAX_CONCURRENT_MODEL_CALLS = 2`. One monotonic start is taken when the
question path begins; the 8.0-second provider budget covers both requests, so
before each request the remaining provider budget is computed and used as the
SDK timeout, and a request is not started once that budget is `<= 0`. The
12.0-second application deadline covers admission wait, provider calls and
processing, and also bounds the semaphore wait. No automatic retries (the
adapter already never retries). Direct-audience questions share the rate
bounds keyed by session id; demo questions are keyed by verified tester id.
Rationale: the MVP scope fixes these numerically and none needs
per-environment tuning yet; adding settings later is additive.

### D5. Local classification, then a strict two-shape provider exchange

- Local classifier: a short reviewed substring list in Russian and English for
  obvious answer requests (e.g. "какой ответ", "сколько получится", "реши за
  меня", "what is x", "the answer"). A match returns `refuse_answer` with
  `degraded=false` and zero provider calls. It is a tripwire, not a safety
  boundary: the intent allowlist and templates are the actual boundary, so a
  miss only costs a provider call.
- Provider request: system instruction fixes the tutor role, the intent
  allowlist, the JSON-only final shape `{"intent": "<code>"}` and the
  no-answer rule; the user message carries only the bounded question text and
  the safe exercise category (level + shape category from `analyze_equation`
  vocabulary — never the root, equation coefficients, tokens, tester identity,
  session id or history). Only `analyze_equation` is declared and the per-turn
  allowlist rejects any other selected tool name, including `validate_step`
  and `check_solution`, before execution. A selected call must parse as the
  strict empty JSON object `{}`; anything else ends the question in the
  fallback. More than one selected call in a response, or a second response
  that again selects a tool call, also ends in the fallback without executing
  another tool or a third request.
- Final response: strict parse of exactly one `intent` key with an allowed
  code; any deviation (unknown code, extra keys, non-JSON, empty) is the safe
  fallback (`code="fallback"`, `degraded=true`). `ask_hint` routes to the
  existing deterministic hint logic and its cap, returns the existing `hint`
  code with `degraded=false`, and raises `hint_level` under
  `complete_question`; every other intent maps to a reviewed Russian template
  with at most the safe category interpolated and `degraded=false`.

### D6. Observations as bounded log events, cost starts as `null`

One info-level log line per question outcome with a fixed vocabulary
(`math_tutor_question` event, outcome, model requests and tool-call counts,
duration ms, provider-reported usage totals) plus per-request debug events
matching the movie pattern. Missing or invalid usage stays `null` (unknown),
never zero; a combined total is `null` when any contributing request omitted
or invalidated its count. No question text, prompt, completion, root,
equation, token, cookie, tester id, session id or other identifier beyond
counts. Cost is recorded as `null` until a verified per-model tariff table
exists; adding one is a constants-plus-docs change, never an assumed zero. No
database row: MT14 is satisfied by log inspection, and no migration is
needed.

### D7. Wire change is additive; minimal client adjustment

`FeedbackRead.code` stays a string, so the new codes need no schema change;
tests assert the full allowed set: `accepted`, `incorrect`, `unsupported`,
`no_progress`, `solved`, `hint`, `explanation`, `refuse_answer`, `off_topic`
and the existing `fallback` for degraded responses. The direct and demo
message routes gain the `begin/cancel/complete` orchestration for `question`
kind only; step and hint paths remain in `message()`. A dedicated
`QuestionRateLimit` exception maps to 429 with the existing `http_error`
envelope and a question-rate message, instead of reusing `SessionLimit`'s
misleading "Session message limit reached" text. The demo client currently
maps every 429 to `kind: "limit"` without reading the response body, so it
cannot distinguish an exhausted session budget from a per-minute question-rate
refusal without parsing Russian error text (brittle) or adding a distinct code
to the published error envelope (touches `error-contract`, out of scope). In
`demo/src/MathExercise.tsx` the `fallback`-specific label becomes a
degraded-aware label (any `degraded=true` feedback shows the honest "answer may
be limited" styling; `explanation`/`refuse_answer`/`off_topic`/`hint` render
as normal feedback), and the shared 429 message becomes an honest generic text
covering both cases, such as «Слишком много запросов или лимит исчерпан.
Подождите минуту или повторите позже.», without client-side distinction; the
existing Vitest cases are updated and new cases cover a model explanation and
a 429 limit response.

## Risks / Trade-offs

- [Local classifier misses a disguised answer request] → The intent allowlist,
  reviewed templates and no-root rule are the boundary; the model still cannot
  emit learner-facing raw text, and a wrong intent yields at worst an
  off-topic template.
- [In-flight reservation makes a timed-out client see 409 on retry] →
  Published behavior (api-contract §Messages): the client GETs to reconcile;
  the reservation is cleared by `complete_question`, which always runs via
  `try/finally`.
- [Process-local rate maps grow] → Pruned on every check and hard-capped; the
  100-session store already bounds the realistic key space.
- [One worker assumption for admission state] → Same already-accepted
  constraint as the session store (single worker, single replica); a topology
  change requires the separate shared-store change.
- [Global rate of 30/min may be wrong in practice] → It is a single constant
  with no migration cost; the live smoke in `feature-037` records actual
  behavior.
- [Provider JSON discipline varies] → The fake scripts both happy and
  malformed shapes offline; the strict parser makes any deviation the safe
  fallback rather than an error.

## Migration Plan

Additive backend and client change; no migration and no deployment-order
dependency. The feature stays behind `MATH_TUTOR_ENABLED` (default false) and
the LLM gates; with the LLM disabled every question returns the degraded
fallback exactly as before, so an intermediate merge is safe. Rollback is
reverting the commit; no data is persisted by this path.

## Open Questions

None - the remaining unknowns (real provider JSON discipline, actual latency
against the 8 s deadline) are recorded by the budgeted live smoke tracked in
`feature-037-math-tutor-question-qa`, without changing the specs or approach.
