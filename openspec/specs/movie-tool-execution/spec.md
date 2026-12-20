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

The capability SHALL offer only the approved tools `search_movies`, `get_movie_details`, and `get_similar_movies`, each with its fixed strict argument schema: `search_movies` takes a required nonblank title of at most 255 characters and an optional integer year from 1000 through 9999; `get_movie_details` and `get_similar_movies` each take a required positive integer movie identifier. It SHALL parse and validate the model's raw arguments and tool names before executing any movie-data operation, and SHALL execute only calls that pass validation.

#### Scenario: Valid selected search
- **WHEN** the model selects one `search_movies` call with valid arguments
- **THEN** the capability executes one search with those arguments and preserves the returned candidates in provider order

#### Scenario: Valid details and similar calls
- **WHEN** the model selects one `get_movie_details` or `get_similar_movies` call with a valid positive movie identifier
- **THEN** the capability executes that call with the given identifier and preserves its normalized result

#### Scenario: Unsupported or malformed call
- **WHEN** the model selects an unsupported name, malformed JSON, arguments over the size bound, or arguments that fail the strict schema
- **THEN** the capability reports a safe execution failure and makes no movie-data request for that call

#### Scenario: Parallel calls in one response
- **WHEN** one model response selects more than one tool call
- **THEN** the capability reports a safe execution failure and executes none of them

### Requirement: Tool result is correlated with a final model response

After each valid tool call, the capability SHALL send the selected call and the server's normalized result back to the model under the selected call identifier, and SHALL repeat this exchange until the model returns usable final text without a tool call or a budget is exhausted. It SHALL also accept a direct first-round text response without calling movie data. The result SHALL carry the final text together with the movie facts the executed tools actually returned.

#### Scenario: One tool round trip
- **WHEN** the model selects one valid call and then returns final text
- **THEN** the next generation includes the selected call followed by its result with the same call identifier, and the capability returns that text with the observed movie facts

#### Scenario: A bounded sequence of rounds
- **WHEN** the model selects further valid calls in later responses within the budgets
- **THEN** each continuation includes every selected call followed by its result under the same call identifier, and the capability returns the final text with the observed movie facts

#### Scenario: Direct final text
- **WHEN** a model response contains usable text and no tool call
- **THEN** the capability returns that text with no movie-data request and no observed facts

#### Scenario: More tool calls after continuation
- **WHEN** a later model response selects another tool call beyond the generation or tool-call budget
- **THEN** the capability reports a safe limit failure and makes no additional external call

### Requirement: Execution remains bounded and safe

The capability SHALL enforce, per invocation: at most four model generations, at most three executed tool calls, a total wall-clock deadline of 45 seconds, at most 500 output tokens per generation, and finite per-call deadlines of at most ten seconds for each model call and five seconds for each movie-data call, with no retries. With one call per generation and the last generation reserved for the final answer, the four-generation budget already bounds execution at three calls; the explicit call budget is the redundant structural guard. It SHALL stop a request whose remaining time cannot fit the next call. Provider and movie-data failures SHALL be reported without raw model arguments, upstream bodies, request URLs, host names, credentials, or stack traces.

#### Scenario: Provider fails
- **WHEN** a generation fails or exceeds its deadline
- **THEN** the capability stops with a safe categorized failure and makes no additional model call

#### Scenario: Movie data fails
- **WHEN** an executed tool call fails or exceeds its deadline
- **THEN** the capability stops with a safe categorized failure and does not request another model call

#### Scenario: Execution limit is reached
- **WHEN** a request would exceed the generation count, the tool-call count, or the total deadline
- **THEN** the capability stops with a safe limit failure and makes no extra external call

### Requirement: The final answer is grounded in observed facts

The capability SHALL instruct the model to answer in the language of the question using only the facts the executed tools returned, to state unknown facts as unknown, to explain at most three similar films, and to compare at most two films from retrieved facts. The returned sources SHALL carry one entry per movie an executed tool actually returned — tool name, identifier, title — in execution order, and SHALL NOT contain films, links, or identifiers that no executed tool returned.

#### Scenario: Answer from retrieved facts
- **WHEN** the final answer is produced after successful tool calls
- **THEN** the returned sources list exactly one entry per returned movie — the tool that returned it, its identifier, and its title — in execution order

#### Scenario: Empty search results
- **WHEN** an executed search returns no movies
- **THEN** that call contributes no source entry and the answer states the films as unknown

#### Scenario: Direct answer without movie data
- **WHEN** the model answers directly without selecting a tool
- **THEN** the capability returns the answer with an empty source list and no invented films
