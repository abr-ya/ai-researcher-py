# Proposal

## Why

The Math Tutor session API and the local browser pilot are delivered, but a free
question still returns a fixed "questions are unavailable" fallback
(`feature-029`). The product MVP requires short model-assisted concept answers
through bounded, reviewed intents (MATH-006–007 in
`docs/capabilities/math-tutor/backlog.md`), and the browser pilot gate that had
to pass first is complete (`feature-031`). This change replaces the fallback
with the bounded model question path and the three typed Math tools, keeping
the engine the sole mathematical authority and the learner safe from raw model
output.

## What Changes

- Add three typed, read-only internal Math tool handlers — `analyze_equation`,
  `validate_step` and `check_solution` — with strict empty-object argument
  schemas; the actual session and step are server context, never model
  arguments. No handler mutates a session, accepts a guessed equation, or
  exposes the private root.
- Replace the fixed question fallback with a bounded model question path:
  local classification of obvious answer requests, one bounded provider prompt
  (question text and safe exercise category only) with only `analyze_equation`
  declared, at most two model requests and one tool call per question, and a
  validated intent mapped to a reviewed Russian template.
- New feedback codes `explanation`, `refuse_answer` and `off_topic` join the
  published set; provider failure, invalid output, quota exhaustion or a
  disabled model keeps the deterministic path usable and returns a safe
  `degraded` response instead of an error.
- Enforce model operating bounds (question length, output tokens, provider and
  application deadlines, question rate, concurrent model calls) and record only
  privacy-safe observations: fixed event vocabulary, counts, durations,
  provider-reported usage and defensible cost or `null` — never question text,
  prompts, completions, the root or any secret.
- Adjust the demo React client minimally so a question renders the real
  explanation instead of asserting questions are unavailable; no new UI
  features, routes or browser API-key paths.

### Out of scope

- Hosted product release and full MT01–20 acceptance (`feature-033`), including
  `ops-022`, `ops-025` and `ops-026` evidence.
- Any change to the three public session operations, their paths, status codes
  or the error envelope; no new HTTP endpoints (the tools are internal).
- Engine mathematics, session store topology, persistence, or a shared store.
- `validate_step`/`check_solution` being offered to the model on question
  turns; they are deterministic handlers tested directly and do not replace the
  pre-commit verdict.
- Live production activation of model questions; the budgeted real
  model-selected `analyze_equation` smoke runs against a development key only.
- Research, Movie and platform CI/deploy behavior.

## Capabilities

### New Capabilities

- `math-tutor-tools`: Typed, read-only Math tool handlers with strict
  empty-object schemas, the bounded model question path (local answer-request
  classification, intent allowlist, reviewed templates, per-question model and
  tool budgets, safe fallback), and privacy-safe usage/cost observations for
  the model path.

### Modified Capabilities

- `math-tutor-session-api`: The "free questions have an honest temporary
  fallback" requirement is replaced — a valid `question` now returns a bounded
  model-assisted intent (`explanation`, `refuse_answer`, `off_topic`) or a safe
  degraded fallback when the provider path is unavailable, with the turn and
  revision accounting, privacy and non-cacheability requirements unchanged.

## Impact

- **Layers:** `api` (session message feedback codes and the demo client label),
  plus service-layer logic under `app/services/` (new tool-handler and question
  module, session message wiring); no `db`, `auth`, `deploy` or `ci` changes;
  `docs` for the Math Tutor product documents and this change's evidence.
- **Code:** `app/services/math_tutor_sessions.py` (question branch),
  new `app/services/` module(s) for tool handlers and the question path,
  `app/schemas/math_tutor.py` (feedback codes), `app/api/v1/math_tutor.py` and
  `app/api/demo/math_tutor.py` only if wiring requires it, `demo/src/MathExercise.tsx`
  and its tests for the label adjustment.
- **Dependencies:** reuses the existing provider-neutral LLM contract
  (`app/core/llm*`, `openspec/specs/llm-provider/spec.md`) and its offline fake;
  no new runtime dependency and no provider change beyond the existing
  polza/OpenAI-SDK path.
- **Contracts:** additive feedback codes in the Math Tutor session snapshot;
  the draft API document already reserves them
  (`docs/capabilities/math-tutor/api-contract.md` §Messages and transitions).
  Research and Movie contracts are untouched.
