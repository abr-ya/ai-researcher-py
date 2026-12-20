# Tasks

## 1. HTTP contract and route

- [x] 1.1 Add strict Movie Research request and response schemas; verify title/year bounds, forbidden fields, nullable summary facts, and OpenAPI schema in focused tests.
- [x] 1.2 Mount `POST /api/v1/movie-research` with a request-scoped `MovieDataService`; verify a valid title/year request returns ordered candidates, a title-only request omits the year filter, and an empty result returns `{"items":[]}` through TestClient and mocked TMDB transport.
- [ ] 1.3 Document the title-search mode and exact request/response in `docs/api-contract.md`; verify its examples against the HTTP contract tests.

## 2. Boundary failures and compatibility

- [x] 2.1 Map every `MovieDataError` category to the fixed safe HTTP 503 envelope; verify disabled configuration, authentication, rate limiting, timeout, transport failure, and malformed upstream response through deterministic API tests without secret leakage.
- [x] 2.2 Verify invalid request bodies answer HTTP 422 and missing/wrong API keys answer HTTP 401 before TMDB network I/O; cover blank/long title, invalid year, and unsupported fields in API tests.
- [ ] 2.3 Run Research and health regression tests, inspect the new OpenAPI route, run Ruff and the isolated pytest suite, and record commands and results in this file before archive.

## Workflow follow-up

- Archive the change only after all tracked tasks pass and the project's commit review gates are satisfied.
