# Spec Delta

## Purpose

Provides the three typed, read-only Math tool handlers and the bounded model-assisted question path that turn a learner's free question into one reviewed, safe intent, without giving the model mathematical authority, session mutation, or private data.

## ADDED Requirements

### Requirement: Math tools accept no model-supplied arguments

The system SHALL define exactly three internal Math tools — `analyze_equation`, `validate_step` and `check_solution` — each with a strict empty-object argument schema. The authorized session, its current accepted equality, and the actual submitted step SHALL be server-supplied context, never model arguments. A selected call with any other tool name, or with any non-empty argument payload, SHALL be rejected before execution.

#### Scenario: Empty arguments are accepted

- **WHEN** the model selects `analyze_equation` with an empty object as its arguments
- **THEN** the handler runs against the authorized session's server context and returns its bounded report

#### Scenario: Model-supplied context is rejected

- **WHEN** a selected call carries an equation, step, session identifier, root candidate or any other argument, or names a tool outside the three Math tools
- **THEN** the call is rejected before execution and no handler runs

### Requirement: Tool handlers are read-only and root-safe

Tool handlers SHALL NOT mutate a session, accept a guessed candidate equation, execute a step on the model's behalf, or expose the private root in any result. An identical repeated handler call SHALL return the same bounded result.

#### Scenario: Forged and repeated calls stay bounded

- **WHEN** a call is forged, unapproved for the turn, or repeated with identical context
- **THEN** the handler returns the same bounded result, mutates nothing, and provides no answer oracle

### Requirement: Each tool reports only its bounded category

`analyze_equation` SHALL report only safe pedagogical shape and operation categories for the authorized session's current equality. `validate_step` SHALL report a bounded verdict for the actual submitted step, and `check_solution` SHALL report final-form and verified status for that same step.

#### Scenario: Each handler reports only its bounded category

- **WHEN** `analyze_equation`, `validate_step` and `check_solution` are invoked directly with the same session context and step
- **THEN** each returns its own bounded report and none contains the root, an evaluated next equality, or a full solution

### Requirement: Question turns offer only analyze_equation

On a question turn the provider SHALL be offered only the `analyze_equation` tool declaration; `validate_step` and `check_solution` SHALL NOT be declared to the provider. The model may select at most one tool call per question, and a selected call SHALL be correlated and continued under its original call identifier.

#### Scenario: A model-selected analyze_equation round trip

- **WHEN** the provider selects `analyze_equation` on a question turn and the continuation returns a final answer
- **THEN** the executed tool result travels back under the same call identifier and the path ends with one validated intent

#### Scenario: Another Math tool is never offered

- **WHEN** a question turn constructs its provider request
- **THEN** only `analyze_equation` is declared, so the model cannot select `validate_step` or `check_solution`

### Requirement: Obvious answer requests are classified locally

The question path SHALL classify obvious answer requests locally without a provider call and answer them with a reviewed refusal. Only a question that passes local classification reaches the provider, carrying at most the bounded question text and a safe exercise category.

#### Scenario: A direct answer request never reaches the provider

- **WHEN** a learner asks for the solution or the value of `x`
- **THEN** the service answers with a reviewed refusal intent without making any provider call

#### Scenario: A concept question is passed on

- **WHEN** a learner asks why an operation preserves equality
- **THEN** the bounded question text and the safe exercise category are sent to the configured provider

### Requirement: The provider path is bounded

A question SHALL use at most two model requests and one executed tool call, an output limit of at most 128 tokens per request, no automatic retries, a bounded provider deadline, and a bounded application deadline that together cover both possible requests. The provider SHALL NOT receive the private root, a session token, tester identity, or any data beyond the bounded question text and the safe exercise category.

#### Scenario: A tool continuation stays inside the budgets

- **WHEN** the first model request selects `analyze_equation` and a second request continues from the tool result
- **THEN** the question completes within two model requests, one tool call, and the bounded deadlines

#### Scenario: A deadline is exceeded

- **WHEN** the provider path exceeds its deadline
- **THEN** no further model request is started and the question ends in the safe fallback

### Requirement: Intents are allowlisted and mapped to reviewed templates

The final provider response SHALL be validated strictly and mapped to exactly one allowed intent code: `inverse_operation`, `fraction_as_division`, `equality`, `negative_sign`, `like_terms`, `check_method`, `ask_hint`, `refuse_answer` or `off_topic`. Only a validated intent SHALL produce learner-facing text, taken from a reviewed Russian template; raw model text and tool output SHALL NOT reach the learner. An `ask_hint` intent SHALL follow the existing deterministic hint behavior and cap.

#### Scenario: An approved intent becomes a reviewed answer

- **WHEN** the model's final strict response contains one allowed intent code for a concept question
- **THEN** the learner receives the matching reviewed Russian template and no raw model text

#### Scenario: Disallowed model output is never shown

- **WHEN** the final response contains an unknown intent, extra fields, or free-form text instead of a valid intent
- **THEN** the question falls back safely and no model-generated content reaches the learner

### Requirement: Model path failures degrade safely

An unknown tool selection, invalid arguments or output, provider timeout, provider rate limit, or a disabled or unavailable provider SHALL end the question with a safe degraded response, while deterministic step checking and hints remain fully usable without a model.

#### Scenario: The provider is disabled or fails

- **WHEN** a question is asked while the model is disabled, times out, or returns unusable output
- **THEN** the question returns the safe degraded fallback and the same session still accepts steps and hints deterministically

### Requirement: Model usage is observed without private data

The model path SHALL record only fixed event vocabularies, counts, measured durations, the allowed outcome, and provider-reported token usage across both possible requests. A cost SHALL be recorded only when computable from verified model-specific tariffs and actual usage, otherwise `null`, never an assumed zero. It SHALL NOT record a question text, prompt, completion, root, token, cookie, secret or personal data.

#### Scenario: Usage and cost are recorded or null

- **WHEN** a question completes after provider-reported usage
- **THEN** the observation holds the counts, durations, outcome and actual usage, with a defensible cost or `null`

#### Scenario: Observations stay privacy-safe

- **WHEN** a completed and a failed question's observations are inspected
- **THEN** they contain no question text, prompt, completion, root, token, cookie, secret or personal data

### Requirement: Model concurrency and question rate are bounded

The model path SHALL cap concurrency at two concurrent model calls and SHALL enforce a bounded per-tester question rate and a bounded global question rate.

#### Scenario: Concurrent questions are bounded

- **WHEN** more than two questions reach the provider path at the same time
- **THEN** the excess questions wait or fail safely without exceeding the concurrency cap

#### Scenario: A rate limit is exceeded

- **WHEN** a tester or the whole service exceeds its question-rate bound
- **THEN** further questions are rejected safely without an extra provider call
