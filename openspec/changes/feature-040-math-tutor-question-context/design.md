# Design

## Context

See `proposal.md` for motivation and `specs/math-tutor-tools/spec.md` for the behavior contract.

Preflight findings (2027-01-01, `master` at `2ca2f5c`, branch `feature-040-math-tutor-question-context`):

- `app/services/math_tutor_tools.py` has three empty-argument tools. `analyze_equation` calls `equation_category` and returns only `{"category": ...}`; the category vocabulary is `one_step_add_sub`, `one_step_mul_div`, `two_step`, `variable_both_sides`, `grouped_fraction`, `fraction_term`, `other_linear`.
- `app/services/math_tutor_questions.py` builds a provider prompt with only `level`, `category` and the learner question (`_user_prompt`). `analyze_equation` is the only tool offered on question turns; after at most one tool continuation, the model must return strict JSON `{"intent": "..."}`. The allowed intents are `inverse_operation`, `fraction_as_division`, `equality`, `negative_sign`, `like_terms`, `check_method`, `ask_hint`, `refuse_answer`, `off_topic`.
- Learner-facing text is always one of the fixed Russian templates (`EXPLANATION_TEMPLATES`, refusal/off-topic/fallback); raw model text and tool output never reach the learner. Local answer-request refusal, 2-request/1-tool/8s/12s/token/rate/concurrency bounds, privacy-safe `math_tutor_question` observations and `degraded=true` fallback are already verified in archived `feature-030` / `feature-037` and `feature-039`.
- Current relevant baseline: `uv run --offline python -m unittest tests.test_math_tutor_tools tests.test_math_tutor_questions -q` -> `40 tests OK`.
- The published `math-tutor-tools` contract currently limits provider context to question text and safe category and forbids sending root, coefficients or equation text; this change keeps that prohibition and adds only fixed-vocabulary structural flags.

## Goals / Non-Goals

**Goals:**

- Give the model enough safe shape context to distinguish fraction, parentheses, both-sides and negative-term equations without sending the equation or its numbers.
- Add reviewed operation-choice intents and Russian templates so questions such as "стоит ли умножить обе части на 4?" receive relevant guidance rather than only a generic equality rule.
- Preserve every existing safety, privacy, rate/concurrency, fallback and response-envelope invariant; prove the new behavior with automated/offline tests. Manual live smoke/real-UI checks are deliberately minimal and separated into proposed `ops-029-math-tutor-question-context-qa`.

**Non-Goals:**

- Sending the actual equation, coefficients, numbers, root, evaluated next equality or full solution to the provider; showing raw model text; changing the browser UI or API wire schemas.
- Adding new model providers, changing the model/limits/budget defaults, adding durable history/analytics, or performing production deployment/rollback in this change (`feature-038` remains separate).

## Decisions

### D1. Safe structural profile from validated tokens

Extend `analyze_equation` to return the existing `category` plus four boolean flags derived from `parse_equation(...).normalized_tokens`:
- `fractions`: a `/` token is present;
- `parentheses`: `(` or `)` is present;
- `variable_both_sides`: `x` appears on both sides of `=`;
- `negative`: a `-` token is present.

The profile is a fixed-key dictionary of booleans and no numbers, coefficients, equation string, root or evaluated equality. Derivation uses the same bounded parser as the engine; unsupported equations keep the existing safe `other_linear` fallback and conservative boolean flags. Alternative "send the equation to the model" was rejected because it contradicts the published provider-context privacy/safety boundary and would let a model see coefficients it does not need.

### D2. Bounded profile in the question prompt

`_user_prompt` includes the profile flags as a fixed-schema line (for example `Признаки уравнения: дроби=да; скобки=нет; x с обеих сторон=нет; минус=нет`) alongside level, category and the bounded question. No equation text, coefficients, numbers, root, tester identity or history is included. The same safe profile is returned if the model selects `analyze_equation`; tool continuation and strict JSON intent validation stay unchanged. The prompt remains bounded and the model cannot supply tool arguments.

### D3. Reviewed operation-choice intents and templates

Add three allowed intents with reviewed Russian templates:
- `multiply_both_sides`: multiplying both sides by the same nonzero number preserves equality; it is useful to clear a fraction/denominator, while without fractions another operation may be simpler.
- `divide_both_sides`: dividing both sides by the same nonzero number preserves equality; useful when `x` has a coefficient, never divide by zero.
- `move_term`: moving a term to the other side changes its sign and preserves equality; collect `x` terms on one side and numbers on the other.

The model chooses one of these (or an existing intent) using the question and structural profile; the server still returns only a reviewed template. We do not add model-supplied numbers or dynamic text, so the "на 4" number in a question is not reflected verbatim if it is not in a safe template; the guidance is still substantially more specific about validity and usefulness. If future requirements need coefficient-specific answers, that requires a separate privacy/contract decision.

### D4. Unchanged transport, bounds and privacy

The HTTP request/response schemas and statuses do not change: explanation still returns `code="explanation"`, `degraded=false`, reviewed `message`, and no question echo or new fields. Direct and demo adapters share the same service. The strict intent parser, allowlist, tool validation, request/tool/deadline/rate/concurrency limits, local answer-request refusal, fallback behavior and privacy-safe log keys stay mandatory. Tests must assert that the prompt/tool report contains no equation text, numbers, coefficients or root and that raw model text never reaches the learner.

## Risks / Trade-offs

- **Model ignores the profile or chooses a generic intent** -> Keep the question and profile in the bounded prompt; add fake-provider tests for operation questions. A separate minimal real-model observation is tracked in proposed `ops-029-math-tutor-question-context-qa`; do not weaken templates or show raw model output here.
- **Structural flags misclassify an unsupported or unusual shape** -> Derive flags only from parsed normalized tokens; fall back to conservative false flags/`other_linear`; cover generated equations and unsafe inputs in tests.
- **Prompt growth raises token usage** -> Profile is a fixed short line with four booleans; existing 512-character question, 512-token output, two-request and provider deadline bounds remain unchanged; actual usage can be checked in the separate QA slice if the owner runs it.
- **Users expect the exact number from their question to be repeated** -> Templates deliberately do not echo model-supplied parameters; document that operation guidance is rule-based and coefficient-free. A future parameterized template would require an explicit contract/privacy change.

## Migration Plan

No database, HTTP schema, config or client migration is planned. Update the Math Tutor tool/question services, tests and documentation; a later normal deployment applies the code. Rollback is a code rollback only, with no schema or configuration state to revert.
