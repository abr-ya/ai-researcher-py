# movie-tool-execution Specification

## Purpose
Defines bounded server-controlled execution of a model-selected movie search tool, so later Movie Research responses can use observed film data without trusting raw model calls.

## Requirements

### Requirement: Execution accepts a bounded question

The internal Movie Research execution capability SHALL accept a nonblank question of at most 500 characters. It SHALL reject an invalid question before any model or movie-data call and SHALL use the server-selected model and output limit rather than values supplied in the question.

#### Scenario: Valid question
- **WHEN** a caller supplies a nonblank question within the length limit
- **THEN** the capability begins a model generation with the server-defined movie search tool available

#### Scenario: Invalid question
- **WHEN** a caller supplies a blank or overlong question
- **THEN** the capability rejects it before any external call

### Requirement: The model can select one allowed movie search

The capability SHALL offer only `search_movies` with a required nonblank title of at most 255 characters and an optional integer year from 1000 through 9999. It SHALL parse and validate the model's raw arguments and tool name before executing a movie-data operation. It SHALL execute at most one selected call.

#### Scenario: Valid selected search
- **WHEN** the model selects one `search_movies` call with valid arguments
- **THEN** the capability executes one search with those arguments and preserves the returned candidates in provider order

#### Scenario: Unsupported or malformed call
- **WHEN** the model selects an unsupported name, malformed JSON, an invalid title or year, or more than one call
- **THEN** the capability reports a safe execution failure and makes no movie-data request

### Requirement: Tool result is correlated with a final model response

After one valid search, the capability SHALL send the selected call and the server's normalized search result back to the model under the selected call identifier, then return the final text and the observed candidates. It SHALL also accept a direct first-round text response without calling movie data.

#### Scenario: One tool round trip
- **WHEN** the model selects one valid search and then returns final text
- **THEN** the second generation includes the selected call followed by its result with the same call identifier, and the capability returns that text with the observed candidates

#### Scenario: Direct final text
- **WHEN** the first model response contains usable text and no tool call
- **THEN** the capability returns that text with no movie-data request and no observed candidates

#### Scenario: More tool calls after continuation
- **WHEN** the second model response selects another tool call or has no usable final text
- **THEN** the capability reports a safe execution failure without executing another tool

### Requirement: Execution remains bounded and safe

The capability SHALL make at most two model generations and one movie-data request per invocation, with a maximum of 500 output tokens per generation and finite per-call deadlines of at most ten seconds for each model call and five seconds for movie data. Provider and movie-data failures SHALL be reported without raw model arguments, upstream bodies, request URLs, host names, credentials, or stack traces.

#### Scenario: Provider fails
- **WHEN** either generation fails or exceeds its deadline
- **THEN** the capability stops with a safe categorized failure and makes no additional model call

#### Scenario: Movie data fails
- **WHEN** the selected search fails or exceeds its deadline
- **THEN** the capability stops with a safe categorized failure and does not request a final model response

#### Scenario: Execution limit is reached
- **WHEN** the model requests work beyond the one-tool, two-generation limit
- **THEN** the capability stops with a safe limit failure and makes no extra external call
