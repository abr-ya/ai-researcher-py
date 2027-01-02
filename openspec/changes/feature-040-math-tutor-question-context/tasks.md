# Tasks

## 1. Preflight and safe equation profile

- [x] 1.1 Record the `feature-040` preflight: inspect `math_tutor_tools.py`, `math_tutor_questions.py`, current `math-tutor-tools` spec, tests and the `feature-033`/`feature-039` baseline; confirm no active OpenSpec change and record baseline `40` targeted tool/question tests OK on 2027-01-01. Verification: findings are recorded in `design.md` Context and baseline command output is recorded.
- [x] 1.2 Extend `analyze_equation` with the bounded boolean structural profile (`fractions`, `parentheses`, `variable_both_sides`, `negative`) derived from parsed normalized tokens while preserving `category` and the empty-argument tool schema. Verification: `uv run --offline python -m unittest tests.test_math_tutor_tools -q` passes with tests for every flag, `other_linear`/unsupported inputs and no numbers, coefficients, equation text, root or evaluated equality in the report.

## 2. Safe prompt context and operation-choice intents

- [x] 2.1 Add the fixed-format structural profile line to `_user_prompt` and update `SYSTEM_INSTRUCTION` without adding equation text, coefficients, numbers, root, token, tester identity or history. Verification: `uv run --offline python -m unittest tests.test_math_tutor_questions -q` passes and asserts the prompt contains the safe flags and none of those private/context markers.
- [x] 2.2 Add allowlisted intents `multiply_both_sides`, `divide_both_sides` and `move_term` with reviewed Russian templates, and keep all existing intents, local refusal, strict intent parsing, `ask_hint`, one-tool/one-continuation and fallback behavior. Verification: `tests.test_math_tutor_questions` covers each new intent/template, disallowed/extra-field output, tool continuation and model failure fallback; test output recorded.

## 3. API integration and privacy regression

- [ ] 3.1 Update or add direct/demo question API tests proving new operation intents return `explanation`/`degraded=false` with the existing `session` envelope and no question echo, new field or state mutation, while answer requests still refuse locally without provider calls. Verification: targeted question/API and offline demo gateway tests pass; record commands and counts.
- [ ] 3.2 Verify privacy and observation behavior remain unchanged: logs expose no question, prompt, equation, root, coefficient, token, cookie or tester/session identifier; no raw model text or tool output reaches learner feedback. Verification: privacy/log tests pass, `uv run --offline ruff check .` passes and targeted offline Python regression counts are recorded.

## 4. Documentation, local regression and bounded live smoke

- [ ] 4.1 Update `docs/capabilities/math-tutor/api-contract.md` (and any affected Math Tutor scope/integration notes) with the safe structural profile, operation-choice intents/templates and the rule-based no-number-echo limitation; update the `feature-040` backlog/status references when implementation is verified. Verification: docs links/format check and `openspec validate feature-040-math-tutor-question-context --strict` pass.
- [ ] 4.2 Run final offline verification on the completed code: `uv run --offline ruff check .`, targeted tool/question/API tests (and offline demo gateway regression), and existing demo client tests if the client is touched (none expected). Record exact commands/counts in the change Verification notes. Verification: all executed checks pass and results are recorded.
- [ ] 4.3 After explicit owner approval and budget, run one bounded live model question asking whether multiplying both sides by 4 is appropriate, verifying a reviewed non-degraded explanation with an observed model request/usage and `cost=null` (or an owner-approved explicit exception), and record only redacted outcome/request/tool/duration/usage/cost data. Verification: redacted live evidence is recorded; no automatic retry, prompt/raw question/root/secret is recorded. Do not run live provider calls in CI.

## Verification

- 2027-01-01, stage 1 (`1.2`): extended `app/services/math_tutor_tools.py` (`analyze_equation` calls a new `equation_profile` returning `category`, `fractions`, `parentheses`, `variable_both_sides`, `negative`); tool description updated. Added tool tests for every flag, unsupported/conservative profile, no digits/equation/coefficient/root in the report and updated the existing question tool-continuation expected report. Verification: `uv run --offline python -m unittest tests.test_math_tutor_tools tests.test_math_tutor_questions -q` -> `42` tests OK; `uv run --offline ruff check .` -> `All checks passed!`; `git diff --check` clean.
- 2027-01-02, stage 2 (`2.1–2.2`): `app/services/math_tutor_questions.py` now imports `equation_profile`, builds a `_question_profile` with validated category/flags, appends the fixed Russian structural line (`дроби`, `скобки`, `x с обеих сторон`, `минус`) to `_user_prompt`, updates `SYSTEM_INSTRUCTION`, and adds reviewed templates/allowed intents `multiply_both_sides`, `divide_both_sides`, `move_term`. Tests assert safe flags in prompts for fraction/parentheses/both-sides/negative equations, no equation/coefficient/number/root/tester markers, all new intent/template mappings and strict parser allowlist; existing refusal, `ask_hint`, tool continuation and fallback tests remain green. Verification: `uv run --offline python -m unittest tests.test_math_tutor_tools tests.test_math_tutor_questions -q` -> `43` tests OK; `uv run --offline ruff check .` -> `All checks passed!`; `git diff --check` clean.

## Workflow follow-up

- Archive this change only after every tracked task and required live evidence (or an explicit owner-approved recorded exception) is complete and the owner approves; keep `feature-038-math-tutor-demo-release` and `ops-025` separate.
- Keep Research/Movie contracts, auth, session/rate/deadline limits and deployment unchanged.
