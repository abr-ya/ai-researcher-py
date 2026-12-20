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
