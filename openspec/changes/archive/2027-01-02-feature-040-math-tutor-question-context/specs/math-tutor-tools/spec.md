# Spec Delta

## MODIFIED Requirements

### Requirement: Each tool reports only its bounded category

`analyze_equation` SHALL report only the fixed category plus boolean structural flags (`fractions`, `parentheses`, `variable_both_sides`, `negative`) for the current equality. `validate_step` SHALL report only a bounded verdict code, and `check_solution` only final-form and verified status, for the actual submitted step. No result SHALL contain coefficients, numbers, equation text, the root, an evaluated next equality or a full solution.

#### Scenario: Each handler reports only its bounded category

- **WHEN** `analyze_equation`, `validate_step` and `check_solution` are invoked directly with the same session context and step
- **THEN** each returns only its own bounded report, `analyze_equation` reports only the category and boolean structural flags, and none contains coefficients, numbers, equation text, the root, an evaluated next equality, or a full solution

#### Scenario: An unknown equation shape stays bounded

- **WHEN** the current accepted equality does not match a more specific fixed category
- **THEN** `analyze_equation` reports only `other_linear` and boolean structural flags without coefficients, numbers or equation terms

#### Scenario: Structural flags remain bounded

- **WHEN** `analyze_equation` is invoked for equations with fractions, parentheses, a variable on both sides, or negative terms
- **THEN** it returns the matching boolean flags only, with no equation text, numbers, coefficients, root or evaluated next equality

### Requirement: Obvious answer requests are classified locally

The question path SHALL classify obvious answer requests locally without a provider call and answer them with the reviewed `refuse_answer` template with `degraded=false`. Only a question that passes local classification reaches the provider, carrying at most the bounded question text, safe exercise category and bounded structural flags. Local classification is a tripwire; the intent allowlist and reviewed templates remain the safety boundary.

#### Scenario: A direct answer request never reaches the provider

- **WHEN** a learner asks for the solution or the value of `x`
- **THEN** the service answers with a reviewed `refuse_answer` feedback without making any provider call

#### Scenario: A concept question is passed on

- **WHEN** a learner asks why an operation preserves equality
- **THEN** the bounded question text, safe exercise category and bounded structural flags are sent to the configured provider

### Requirement: The provider path is bounded

A question SHALL use at most two model requests, one tool call, 512 output tokens per request, no automatic retries, an 8.0-second provider deadline and a 12.0-second application deadline. Before each request the remaining provider budget SHALL be its timeout; no request SHALL start once exhausted. The provider SHALL receive only the bounded question text, safe category and structural flags, never root, coefficients, numbers, equation text, token, tester identity or history.

#### Scenario: A tool continuation stays inside the budgets

- **WHEN** the first model request selects `analyze_equation` and a second request continues from the tool result
- **THEN** the question completes within two model requests, one tool call, at most 512 output tokens per request, and the shared 8.0-second provider budget and 12.0-second application deadline

#### Scenario: A deadline is exceeded

- **WHEN** the provider path exceeds its deadline or a first request consumes the provider budget
- **THEN** no further model request is started and the question ends in the safe fallback

#### Scenario: The prompt carries no private context

- **WHEN** a provider request is constructed for a concept question
- **THEN** its content carries only the bounded question text, safe exercise category and bounded structural flags, with no root, coefficients, numbers, equation text, token, tester identity or history

### Requirement: Intents are allowlisted and mapped to reviewed templates

The final response SHALL be one JSON object with only `intent` and one allowed code: `inverse_operation`, `fraction_as_division`, `equality`, `negative_sign`, `like_terms`, `check_method`, `multiply_both_sides`, `divide_both_sides`, `move_term`, `ask_hint`, `refuse_answer` or `off_topic`. Only a validated intent maps to a reviewed Russian template; raw model text and tool output SHALL NOT reach learners; `ask_hint` keeps deterministic hints and caps.

#### Scenario: An approved intent becomes a reviewed answer

- **WHEN** the model's final strict response contains one allowed intent code for a concept question
- **THEN** the learner receives the matching reviewed Russian template and no raw model text

#### Scenario: Disallowed model output is never shown

- **WHEN** the final response contains an unknown intent, extra fields, or free-form text instead of a valid intent
- **THEN** the question falls back safely and no model-generated content reaches the learner

#### Scenario: An ask_hint intent uses the deterministic hint

- **WHEN** the model's final strict response is `ask_hint`
- **THEN** the learner receives the existing deterministic hint feedback within its level cap and no model-generated text

#### Scenario: The tool continuation asks for JSON format

- **WHEN** the model has selected an approved `analyze_equation` call and the server sends its result back
- **THEN** the continuation requests JSON-object response format and still validates the returned content with the strict intent parser

#### Scenario: An operation-choice intent maps to reviewed guidance

- **WHEN** the model's final strict response chooses `multiply_both_sides`, `divide_both_sides` or `move_term`
- **THEN** the learner receives the matching reviewed Russian operation guidance and no raw model text
