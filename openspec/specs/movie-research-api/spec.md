# movie-research-api Specification

## Purpose
Defines the public Movie Research API contract for finding film candidates by title while preserving authorization, safe errors, and the existing Research API.

## Requirements

### Requirement: Authorized movie search accepts a title and optional year

The service SHALL expose `POST /api/v1/movie-research` under the versioned API key policy. The JSON body SHALL contain a nonblank `title` of at most 255 characters and MAY contain an integer `year` from 1000 through 9999. The operation SHALL reject unsupported body fields and invalid values before any movie-data request.

#### Scenario: Valid title and year
- **WHEN** an authorized client posts `{"title":"The Matrix","year":1999}`
- **THEN** the service searches movie data with that title and year

#### Scenario: Title without year
- **WHEN** an authorized client posts `{"title":"The Matrix"}`
- **THEN** the service searches movie data by title without a year filter

#### Scenario: Invalid request
- **WHEN** an authorized client posts a blank or overlong title, a year outside the permitted range, or an unsupported field
- **THEN** the service answers HTTP 422 with the published validation error envelope and makes no movie-data request

#### Scenario: Missing API key
- **WHEN** a client posts to the route without the configured `X-API-Key`
- **THEN** the service answers HTTP 401 with the published error envelope and makes no movie-data request

### Requirement: Movie search returns bounded candidates

On success the service SHALL answer HTTP 200 with `{"items":[...]}`. Each item SHALL contain `movie_id` as a positive integer, a nonblank `title`, and nullable `release_date` and `overview` strings. It SHALL preserve movie-data order, return at most ten items, and SHALL NOT select a film or present a generated answer.

#### Scenario: Several candidates
- **WHEN** movie data returns multiple matching summaries
- **THEN** the response contains the candidates in their reported order with their available fields

#### Scenario: No candidates
- **WHEN** movie data returns no matching summaries
- **THEN** the service answers HTTP 200 with `{"items":[]}`

#### Scenario: Optional facts are absent
- **WHEN** a summary has no release date or overview
- **THEN** the response keeps those fields `null`

### Requirement: Movie-data failure is safe at the API boundary

The service SHALL answer a movie-data failure with HTTP 503 and the published `service_unavailable` error envelope using the fixed message `Service temporarily unavailable`. It SHALL NOT expose upstream bodies, request URLs, credentials, exception text, or host names.

#### Scenario: Provider is disabled or unavailable
- **WHEN** the server has movie data disabled or the provider reports authentication, rate limiting, transport, or server failure
- **THEN** the service answers HTTP 503 with the fixed safe error and no movie candidates

#### Scenario: Provider times out or returns malformed data
- **WHEN** the movie-data call times out or its response cannot be normalized
- **THEN** the service answers HTTP 503 with the fixed safe error and no upstream detail

### Requirement: Existing service contracts remain compatible

Adding the Movie Research route SHALL leave the existing Research CRUD, health, and error behavior unchanged and SHALL document the new request and response in OpenAPI.

#### Scenario: Existing endpoints are called
- **WHEN** a client calls a previously supported Research or health endpoint
- **THEN** that endpoint retains its published request, authorization, status, and response contract

### Requirement: Authorized movie Q&A accepts a bounded question

The service SHALL expose `POST /api/v1/movie-research/query` under the versioned API key policy. The JSON body SHALL contain a nonblank `query` of at most 500 characters and SHALL reject unsupported body fields and invalid values with the published validation error envelope before any model or movie-data call. The existing title-search route at `POST /api/v1/movie-research` SHALL keep its published contract unchanged.

#### Scenario: Valid question
- **WHEN** an authorized client posts `{"query":"Find films similar to Inception (2010)"}`
- **THEN** the service starts one bounded execution with the approved movie tools available to the model

#### Scenario: Invalid request
- **WHEN** an authorized client posts a blank or overlong query, or an unsupported field
- **THEN** the service answers HTTP 422 with the published validation error envelope and makes no model or movie-data call

#### Scenario: Missing API key
- **WHEN** a client posts to the route without the configured `X-API-Key`
- **THEN** the service answers HTTP 401 with the published error envelope and makes no model or movie-data call

### Requirement: Movie Q&A returns a grounded answer with sources

On success the service SHALL answer HTTP 200 with `answer`, `sources`, and the additive `trace` and `usage` fields defined below. The answer SHALL be the final model text in the language of the question. Each source SHALL carry `tool`, a positive integer `movie_id`, a nonblank `title`, and a nullable `release_date`, and no film no executed tool returned SHALL appear. The response SHALL NOT contain a `cost` field in this change.

#### Scenario: Grounded answer
- **WHEN** the bounded execution completes after successful tool calls
- **THEN** the response carries the final answer and one source entry per returned movie, in execution order

#### Scenario: Direct answer without tools
- **WHEN** the model answers directly without selecting a tool
- **THEN** the response carries that answer with `sources: []`

#### Scenario: Empty search results
- **WHEN** an executed search returns no movies
- **THEN** the response carries no source entry for that call

#### Scenario: Source facts are absent
- **WHEN** a returned movie has no release date
- **THEN** the corresponding source keeps `release_date` `null`

### Requirement: Movie Q&A failures are safe at the API boundary

The service SHALL answer an execution, provider, or movie-data failure of the Q&A route with HTTP 503 and the published `service_unavailable` error envelope using the fixed message `Service temporarily unavailable`, including the cases where the LLM or TMDB access is disabled. It SHALL NOT expose model arguments, upstream bodies, request URLs, credentials, exception text, or host names.

#### Scenario: Dependencies are disabled or fail
- **WHEN** the server has the LLM or movie data disabled, or a provider, movie-data, or execution failure occurs, including the execution budgets being exhausted
- **THEN** the service answers HTTP 503 with the fixed safe error and no answer or sources

### Requirement: Movie Q&A exposes a sanitized execution trace

An authorized successful Q&A response SHALL include `trace` as an ordered array of events. Each event SHALL have `sequence` (a one-based integer), `kind` (`request`, `model`, `tool`, or `completion`), `outcome` (`started` or `completed`), `duration_ms` (a nonnegative integer or `null`), and `tool_name` (an approved movie-tool name or `null`). The trace SHALL exclude prompts, answers, raw arguments, tool results, movie facts, provider call IDs, secrets, and chain-of-thought.

#### Scenario: Direct answer trace
- **WHEN** an authorized Q&A request succeeds without a movie-tool call
- **THEN** the trace contains request start, one model event, and completion in strictly increasing sequence order, with no tool event

#### Scenario: Multi-round trace
- **WHEN** an authorized Q&A request succeeds after two approved movie-tool calls
- **THEN** the trace contains each model and tool event once in observed order, with tool names from the approved allowlist and measured operation durations

### Requirement: Movie Q&A reports observed usage with unknown values intact

An authorized successful Q&A response SHALL include `usage` with nonnegative integer `duration_ms`, `model_calls`, and `tool_calls`, plus nullable nonnegative integer `input_tokens` and `output_tokens`. Call counts SHALL count started external attempts. Token totals SHALL sum provider-reported values only when that count is known for every completed generation; otherwise that total SHALL be `null`. A reported zero SHALL remain zero.

#### Scenario: Fully reported usage
- **WHEN** every completed generation reports input and output tokens
- **THEN** the response totals match the observed generations and executed tools, and token totals equal the sums of provider counts

#### Scenario: Incomplete provider usage
- **WHEN** one completed generation omits its input-token count but every generation reports output tokens
- **THEN** `input_tokens` is `null`, `output_tokens` is the reported sum, and call and duration metrics remain present

#### Scenario: Failure keeps the existing error body
- **WHEN** a Q&A execution fails after some operations were observed
- **THEN** the client still receives only the published safe HTTP 503 error envelope, with no `trace` or `usage` fields in that error body
