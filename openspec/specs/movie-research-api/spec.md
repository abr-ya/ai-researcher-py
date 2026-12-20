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

On success the service SHALL answer HTTP 200 with `answer`, the final model text in the language of the question, and `sources`, a flat ordered list with one entry per movie the executed tools actually returned. Each source SHALL contain `tool`, a positive integer `movie_id`, a nonblank `title`, and a nullable `release_date`. No film, identifier, or link that no executed tool returned SHALL appear, and no trace, usage, or cost field SHALL be included in this change.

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
