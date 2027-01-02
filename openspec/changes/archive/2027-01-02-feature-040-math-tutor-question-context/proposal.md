# Proposal

## Why

The Math Tutor free-question path is safe but too disconnected from the exercise. The provider currently receives only the level, the safe equation category and the learner's question; `analyze_equation` returns only that category; and the learner always receives one of the fixed reviewed templates. A question such as "стоит ли умножить обе части на 4?" therefore cannot distinguish a fraction equation from a plain two-step equation and usually receives a generic equality rule. Improving the safe context and reviewed intent vocabulary will make answers useful without weakening the answer-leakage and privacy boundary.

## What Changes

- Extend the internal `analyze_equation` tool from one category string to a bounded safe structural profile: the existing fixed category plus boolean shape flags (fractions, parentheses, variable on both sides, negative sign) derived from validated tokens. No equation text, coefficients, numbers, root, evaluated next equality or solution may appear in the result.
- Include that bounded profile in the provider prompt alongside the level and question, while keeping the provider path free of coefficients, equation text, root, token, tester identity and history.
- Add reviewed question intents and Russian templates for operation-choice questions: `multiply_both_sides`, `divide_both_sides` and `move_term`, with guidance that remains valid whether or not the equation has fractions; keep the existing intents, local answer-request refusal, strict JSON intent parser, tool allowlist, request/deadline/rate/concurrency bounds and degraded fallback.
- Update fake-provider/tool/API tests and documentation; verification in this change is automated/offline only. The separate manual bounded live smoke/real-UI QA slice is tracked as proposed `ops-029-math-tutor-question-context-qa` and requires its own owner approval and budget. No HTTP wire shape, status code, session behavior or database migration changes.

Out of scope: sending the actual equation, coefficients, numbers, root or evaluated next equality to the provider; showing raw model text or tool output to the learner; changing the browser UI, auth, session store, rates, budgets, model/provider configuration or deployment; production release/rollback (`feature-038`) and host/database changes.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `math-tutor-tools`: Extend the bounded `analyze_equation` report and question prompt with safe structural flags, and add reviewed operation-choice intents/templates while preserving the no-root/no-coefficient/no-raw-output safety contract.

## Impact

- **Layers:** `api` (Math Tutor tool and question service behavior; existing REST envelopes unchanged) and `docs` (contract/progress references). Tests and CI remain offline and secret-free; no database or migration changes.
- **Runtime/security:** The provider sees a fixed-vocabulary structural profile instead of the equation or its numbers; only reviewed Russian templates reach the learner. Existing answer-request refusal, prompt-injection checks, deadline/rate/concurrency limits and privacy-safe log fields remain mandatory.
- **Verification:** Targeted offline Python tests plus the existing question/API regression suite; a live provider smoke requires a separate explicit owner approval and budget and is not part of CI.
