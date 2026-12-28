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

## Capabilities

### New Capabilities

None. This change performs and records verification; it does not alter product
behavior.

### Modified Capabilities

None. Normative behavior remains in `feature-030` and the existing Math Tutor
specifications.

## Impact

- **Layers:** `docs` only for evidence and manual-testing records; no product
  code, settings, database schema, endpoints or deployment changes.
- **Provider spend:** exactly one budgeted live smoke plus one bounded degraded
  case with an owner-approved development key; no CI or production activation.
- **Dependencies:** `feature-030-math-tutor-question-intents` must be
  implemented before these checks run.
