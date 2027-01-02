# math-tutor-tools Specification

## Purpose

Provides the three typed, read-only Math tool handlers and the bounded model-assisted question path that turn a learner's free question into one reviewed, safe intent, without giving the model mathematical authority, session mutation, or private data.

## Requirements

### Requirement: Math tools accept no model-supplied arguments

The system SHALL define exactly three internal Math tools — `analyze_equation`, `validate_step` and `check_solution` — each with a strict empty-object argument schema. The authorized session, current equality and actual submitted step SHALL be server-supplied context, never model arguments. Selected arguments SHALL parse as a single JSON object with no keys (`{}`); malformed, non-object or non-empty arguments, or a tool outside the three, SHALL be rejected before execution.

#### Scenario: Empty arguments are accepted

- **WHEN** the model selects `analyze_equation` with an empty JSON object as its arguments
- **THEN** the handler runs against the authorized session's server context and returns its bounded report

#### Scenario: Model-supplied context is rejected

- **WHEN** a selected call carries an equation, step, session identifier, root candidate or any other argument, or names a tool outside the three Math tools
- **THEN** the call is rejected before execution and no handler runs

#### Scenario: Malformed arguments are rejected

- **WHEN** a selected call carries missing, malformed, non-object or non-empty arguments
- **THEN** the call is rejected before execution and no handler runs

#### Scenario: An unapproved Math tool is rejected on a question turn

- **WHEN** a question turn receives a selected call naming `validate_step` or `check_solution` instead of `analyze_equation`
- **THEN** the call is rejected before execution, no handler runs, and the question ends in the safe fallback

### Requirement: Tool handlers are read-only and root-safe

Tool handlers SHALL NOT mutate a session, accept a guessed candidate equation, execute a step on the model's behalf, or expose the private root in any result. A rejected or forged call SHALL execute no handler and mutate nothing. An identical repeated call of an approved handler with the same server context SHALL return the same bounded result.

#### Scenario: Repeated approved calls stay bounded

- **WHEN** an approved handler is invoked again with identical server context
- **THEN** it returns the same bounded result, mutates nothing, and provides no answer oracle

#### Scenario: A forged call stays rejected

- **WHEN** a call is forged or unapproved for the turn
- **THEN** it is rejected before execution, no handler runs, and nothing is mutated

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

### Requirement: Question turns offer only analyze_equation

On a question turn the provider SHALL be offered only the `analyze_equation` declaration; any selected call naming another tool, including `validate_step` or `check_solution`, SHALL be rejected before execution. The model may select at most one tool call per question, correlated and continued under its original call identifier; more calls or a third request SHALL end in the safe fallback.

#### Scenario: A model-selected analyze_equation round trip

- **WHEN** the provider selects `analyze_equation` on a question turn and the continuation returns a final answer
- **THEN** the executed tool result travels back under the same call identifier and the path ends with one validated intent

#### Scenario: Another Math tool is never offered

- **WHEN** a question turn constructs its provider request
- **THEN** only `analyze_equation` is declared, so the model cannot select `validate_step` or `check_solution`

#### Scenario: Multiple tool calls fall back safely

- **WHEN** a provider response contains more than one tool call, or the continuation again selects a tool call
- **THEN** no additional tool runs, no third request starts, and the question ends in the safe fallback

### Requirement: Obvious answer requests are classified locally

The question path SHALL classify obvious answer requests locally without a provider call and answer them with the reviewed `refuse_answer` template with `degraded=false`. Only a question that passes local classification reaches the provider, carrying at most the bounded question text, safe exercise category and bounded structural flags. Local classification is a tripwire; the intent allowlist and reviewed templates remain the safety boundary.

#### Scenario: A direct answer request never reaches the provider

- **WHEN** a learner asks for the solution or the value of `x`
- **THEN** the service answers with a reviewed `refuse_answer` feedback without making any provider call

#### Scenario: A concept question is passed on

- **WHEN** a learner asks why an operation preserves equality
- **THEN** the bounded question text, safe exercise category and bounded structural flags are sent to the configured provider

### Requirement: The provider path is bounded

A question SHALL use at most two model requests, one executed tool call, at most 512 output tokens per request, no automatic retries, an 8.0-second total provider deadline and a 12.0-second application deadline covering admission and processing. Before each request the remaining provider budget SHALL be its timeout; no request SHALL start once exhausted. The provider SHALL receive only the bounded question text, safe category and structural flags, never root, coefficients, numbers, equation text, token, tester identity or history.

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

### Requirement: Model path failures degrade safely

An unknown or unapproved tool selection, multiple calls, invalid arguments or output, deadline exhaustion, concurrency rejection, provider failure, rate limit or quota exhaustion, or a disabled provider SHALL end the question with the safe degraded `fallback` (`degraded=true`). Deterministic step checking and hints SHALL remain usable. The service's own question-rate limit is a separate 429 refusal with no turn and no provider call.

#### Scenario: The provider is disabled or fails

- **WHEN** a question is asked while the model is disabled, times out, exceeds its deadline, or returns unusable output
- **THEN** the question returns the safe degraded `fallback` with `degraded=true` and the same session still accepts steps and hints deterministically

#### Scenario: Excess concurrency fails safely

- **WHEN** more than two questions reach the provider path at the same time and an excess question cannot be admitted within the remaining application deadline
- **THEN** it ends in the safe degraded `fallback` without starting an extra provider call

### Requirement: Model usage is observed without private data

The model path SHALL record only fixed event vocabularies, counts, durations, outcome and provider-reported token usage across both requests. Missing or invalid usage SHALL stay `null`, never zero; a total with any unknown count SHALL stay `null`. Cost SHALL be computed only from verified model-specific tariffs and actual usage, otherwise `null`. It SHALL NOT record question text, prompts, completions, root, equation, token, cookie, secret, personal data, tester or session identifiers.

#### Scenario: Usage and cost are recorded or null

- **WHEN** a question completes after provider-reported usage
- **THEN** the observation holds the counts, durations, outcome and actual usage, with a defensible cost or `null`

#### Scenario: Unknown usage stays unknown

- **WHEN** a provider omits or invalidates a usage count
- **THEN** the observation records the count and any affected total as `null`, not zero

#### Scenario: Observations stay privacy-safe

- **WHEN** a completed and a failed question's observations are inspected
- **THEN** they contain no question text, prompt, completion, root, equation, token, cookie, secret, personal data or tester or session identifier

### Requirement: Model concurrency and question rate are bounded

The model path SHALL cap concurrency at two concurrent model calls and enforce at most 10 questions/minute per tester and 30/minute globally; direct-audience questions are keyed by session ID. Excess concurrency SHALL wait only within the remaining application deadline or end in the degraded `fallback` without an extra provider call. A question over the rate bound SHALL answer 429 with the existing `http_error` code without consuming a turn, changing revision or calling the provider.

#### Scenario: Concurrent questions are bounded

- **WHEN** more than two questions reach the provider path at the same time
- **THEN** the excess question waits only within the remaining application deadline or ends in the safe degraded fallback, without exceeding the concurrency cap or starting an extra provider call

#### Scenario: A rate limit is exceeded

- **WHEN** a tester or the whole service exceeds its question-rate bound
- **THEN** the question answers 429 with the existing `http_error` code without consuming a turn, changing the revision, or making an extra provider call
