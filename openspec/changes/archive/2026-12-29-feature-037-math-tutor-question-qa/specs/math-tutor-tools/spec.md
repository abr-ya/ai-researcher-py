## MODIFIED Requirements

### Requirement: The provider path is bounded

A question SHALL use at most two model requests, one executed tool call, at most 512 output tokens per request, no automatic retries, an 8.0-second total provider deadline and a 12.0-second application deadline covering admission and processing. Before each request the remaining provider budget SHALL be its timeout; no request SHALL start once exhausted. The provider SHALL receive only the bounded question text and safe category, never root, coefficients, token, tester identity or history.

#### Scenario: A tool continuation stays inside the budgets

- **WHEN** the first model request selects `analyze_equation` and a second request continues from the tool result
- **THEN** the question completes within two model requests, one tool call, at most 512 output tokens per request, and the shared 8.0-second provider budget and 12.0-second application deadline

#### Scenario: A deadline is exceeded

- **WHEN** the provider path exceeds its deadline or a first request consumes the provider budget
- **THEN** no further model request is started and the question ends in the safe fallback

#### Scenario: The prompt carries no private context

- **WHEN** a provider request is constructed for a concept question
- **THEN** its content carries only the bounded question text and the safe exercise category, with no root, equation coefficients, token, tester identity or history

### Requirement: Intents are allowlisted and mapped to reviewed templates

The final provider response SHALL be one JSON object with only the key `intent` and one allowed code: `inverse_operation`, `fraction_as_division`, `equality`, `negative_sign`, `like_terms`, `check_method`, `ask_hint`, `refuse_answer` or `off_topic`. After an approved tool call, the continuation SHALL request JSON-object response format from the provider. Only a validated intent SHALL produce learner-facing text from a reviewed Russian template; raw model text and tool output SHALL NOT reach the learner. `ask_hint` SHALL follow the existing deterministic hint behavior and cap.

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
