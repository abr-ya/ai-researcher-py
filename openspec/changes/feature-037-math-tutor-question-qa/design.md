# Design

## Context

`feature-030-math-tutor-question-intents` ships the bounded question path with
offline scripted providers and focused API tests. The only remaining
`feature-030` verification item was a budgeted live model-selected
`analyze_equation` smoke with a degraded case. The owner asked to move manual
checks out of `feature-030` into a separate QA change and keep only a small
happy-path check there.

## Decisions

### D1. Separate QA change, no runtime behavior change

This change owns the manual checks and redacted evidence. It adds no routes,
settings, tables, migrations, dependencies or code behavior. If a live check
fails, record the failure with redacted evidence and open a separate fix; do
not weaken the published contracts in this change.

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

- [Provider JSON discipline varies] -> The smoke records the actual behavior;
  failure opens a separate fix and is not hidden by fabricated evidence.
- [No live check recorded yet] -> The QA change remains open until the smoke is
  actually run with an approved key.
