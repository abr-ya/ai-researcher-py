# Proposal

## Why

`feature-030-math-tutor-question-intents` implements and verifies the bounded
Math Tutor question path with offline fake providers. Its remaining live model
smoke and manual acceptance checks should not block archiving that
implementation slice. Move those manual checks into this separate QA change so
`feature-030` keeps only offline implementation and a small happy-path check.

## What Changes

- Record and run the one budgeted live model smoke with an owner-approved
  development key (never CI): a real question that produces an actual
  model-selected `analyze_equation` call and a valid reviewed intent.
- Record one degraded live case (timeout or disabled model) and verify the
  learner receives the safe `fallback` with `degraded=true` while steps and
  hints still work.
- Record redacted evidence only: request/tool counts, duration, provider usage,
  outcome and no question text, prompt, completion, root, token, cookie, secret
  or identifier.
- After live diagnosis showed that 128 output tokens can be exhausted before a
  tool call, raise the Math Tutor question cap to 512 tokens per model request
  and verify the bound offline. Keep the two-request limit and deadlines.
- After a successful diagnostic with JSON mode only on the tool continuation,
  add an optional provider-neutral JSON response request and use it for the
  Math Tutor final intent. Keep strict parsing and reviewed templates.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

`math-tutor-tools`: the provider question output-token cap changes from 128 to
512 per request, and the final tool continuation requests JSON format.
`llm-provider`: requests may optionally ask for one JSON object. The accepted
intents and learner-facing responses do not change.

## Impact

- **Layers:** `research` question service, provider contract/adapter, tests and
  docs; no database schema, endpoints or deployment changes.
- **Provider spend:** owner-approved diagnostic calls within a 20 ₽ ceiling;
  no CI or production activation. The cap change needs no paid test by itself.
- **Dependencies:** `feature-030-math-tutor-question-intents` must be
  implemented before these checks run.
