# Design

## Context

`feature-030-math-tutor-question-intents` ships the bounded question path with
offline scripted providers and focused API tests. The only remaining
`feature-030` verification item was a budgeted live model-selected
`analyze_equation` smoke with a degraded case. The owner asked to move manual
checks out of `feature-030` into a separate QA change and keep only a small
happy-path check there.

## Decisions

### D1. QA change with a bounded token-cap correction

This change owns the manual checks and redacted evidence. Live diagnosis showed
that 128 output tokens could expire during model reasoning before a tool call;
the owner requested an increased cap in this branch. Raise the question path to
512 output tokens per model request, keeping the two-request/tool/deadline bounds
and strict intent parser. It adds no routes, settings, tables, migrations or
dependencies. The final-JSON formatting failure is addressed by D1a below.

### D1a. Request JSON mode for the final intent

The next owner-authorized live diagnostic selected `analyze_equation` at 512
tokens and returned a valid reviewed intent when JSON mode was requested on
the continuation only. Add an optional `response_format="json_object"` to the
provider-neutral request and serialize it in the Polza adapter. Math Tutor sets
it only after a tool call. Keep the first request's tool-selection behavior,
the strict parser, allowlist, reviewed templates and all existing bounds.

### D2. Bounded live smoke with development credentials only

Run from a host that can reach the configured provider endpoint (the build host
may need the VPS SOCKS tunnel), with `LLM_ENABLED=true` and a temporary
development key kept outside the repository and logs. Create one direct session
with `MATH_TUTOR_ENABLED=true`, send one concept question that should select
`analyze_equation`, and capture only the redacted outcome and counts. Never
run this in CI or against production.

### D3. Degraded case and evidence discipline

Run one degraded case (forced provider timeout or LLM disabled) and confirm the
response is `200` with `code="fallback"` and `degraded=true`, one turn and one
revision consumed, and later step/hint calls still work. Record counts,
duration, provider-reported usage (`null` when unknown), cost `null` and
outcome; never record question text, prompts, completions, root, equation,
cookies, tokens, tester/session identifiers or secrets.

## Risks / Trade-offs

- [The tariff cannot guarantee a 0.10 ₽ charge from an output cap alone] ->
  At the published 12.41 ₽ input / 49.65 ₽ output per million tokens, two full
  512-token outputs plus 2,000 input tokens would be about 0.076 ₽. Actual
  input tokens and provider billing vary; do not claim a hard price ceiling.
- [Provider JSON discipline varies] -> The smoke records the actual behavior;
  failure opens a separate fix and is not hidden by fabricated evidence.
- [Model behavior can vary between requests] -> The successful live check is
  recorded with redacted counts; later hosted acceptance remains a separate gate.
