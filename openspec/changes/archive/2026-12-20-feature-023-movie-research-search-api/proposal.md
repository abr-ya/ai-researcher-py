# Proposal

## Why

The service has bounded TMDB movie operations but no public Movie Research route. An authenticated search slice gives API clients a usable, testable entry point for CAP-001 before the model-selected tool loop is built.

## What Changes

- Add `POST /api/v1/movie-research` for title and optional year search. Return up to ten normalized movie candidates, including an empty list when nothing matches. This endpoint does not claim to answer a free-form research question.
- Keep `X-API-Key`, the published error envelope, and existing Research and health behavior. Map unavailable movie data to HTTP 503 with fixed safe text.
- Document the new request and response and verify the HTTP path with mocked TMDB transport.
- Out of scope: LLM orchestration, details and similar-film calls through the route, grounded prose, trace, usage/cost, persistence, database changes, and a live or production release.

## Capabilities

### New Capabilities

- `movie-research-api`: The public, authorized Movie Research search contract and its behavior when movie data cannot be retrieved.

### Modified Capabilities

None. The versioned API's existing authorization and error rules already cover the new route.

## Impact

- Layers: `api`, `research`, `docs`.
- New request/response schemas, one API route, service-layer composition with the existing `movie-data` service, API documentation and deterministic HTTP tests.
- No schema migration, new dependency, or change to `/api/v1/research`.
