# Tasks

## 1. HTTP contract and route

- [x] 1.1 Add strict Movie Research request and response schemas; verify title/year bounds, forbidden fields, nullable summary facts, and OpenAPI schema in focused tests.
- [x] 1.2 Mount `POST /api/v1/movie-research` with a request-scoped `MovieDataService`; verify a valid title/year request returns ordered candidates, a title-only request omits the year filter, and an empty result returns `{"items":[]}` through TestClient and mocked TMDB transport.
- [x] 1.3 Document the title-search mode and exact request/response in `docs/api-contract.md`; verify its examples against the HTTP contract tests.

## 2. Boundary failures and compatibility

- [x] 2.1 Map every `MovieDataError` category to the fixed safe HTTP 503 envelope; verify disabled configuration, authentication, rate limiting, timeout, transport failure, and malformed upstream response through deterministic API tests without secret leakage.
- [x] 2.2 Verify invalid request bodies answer HTTP 422 and missing/wrong API keys answer HTTP 401 before TMDB network I/O; cover blank/long title, invalid year, and unsupported fields in API tests.
- [x] 2.3 Run Research and health regression tests, inspect the new OpenAPI route, run Ruff and the isolated pytest suite, and record commands and results in this file before archive.

## Workflow follow-up

- Archive the change only after all tracked tasks pass and the project's commit review gates are satisfied.

## Verification

| Check | Result |
|---|---|
| 1.1–1.2 HTTP contract and route | `uv run pytest tests/test_movie_research_api.py -q` — `37 passed`: ordered candidates with title/year sent to `/search/movie`, title-only request omits `primary_release_year` and trims the title, 12 results capped to 10 in provider order, absent/blank facts answer `null`, 11 invalid bodies answer `422` without a movie-data request, missing/wrong key answers `401` without a movie-data request, non-JSON body answers `400`, OpenAPI exposes the route and its schemas |
| 2.1 failure mapping | `37 passed` includes: every `MovieDataErrorCategory` answers the fixed `503` envelope; real provider 401/429/500/404, malformed JSON, malformed payload, timeout and transport failure answer `503` with no upstream body, token or origin; disabled TMDB answers `503`; the request-scoped service is closed after success and after failure |
| 2.2 compatibility and security | `uv run pytest tests/test_security.py -q` — `18 passed`; the movie route is in the `X-API-Key` matrix; combined focused run `55 passed` |
| 1.3 documentation | `docs/api-contract.md` request/response example matches the values of the HTTP contract test; `README.md` lists the route |
| 2.3 lint | `uv run ruff check .` — `All checks passed!` |
| 2.3 full isolated suite | `TEST_DATABASE_URL=... docker/compose.test.yml` (postgres:17-alpine) `uv run pytest -q` — `593 passed in 29.08s` (includes Research CRUD, health and error-contract regressions) |
| OpenAPI route inspection | `/openapi.json` exposes `POST /api/v1/movie-research` with `MovieResearchRequest`, `MovieResearchResponse`, `MovieSummaryRead` — asserted in `test_the_movie_search_route_is_documented_in_openapi` |
| OpenSpec | `openspec validate feature-023-movie-research-search-api --strict` — valid |
