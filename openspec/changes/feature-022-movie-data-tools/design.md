# Design

## Context

See proposal.md and the two delta specs. ADR 0002 assigns TMDB operations to the product change and keeps the new movie route separate from the existing Research API. The provider-neutral LLM contract now transports calls but never executes them. The service has one settings object and no product-specific HTTP client. `httpx` is currently a development dependency, so direct runtime use requires moving it to runtime dependencies and updating `uv.lock`.

The TMDB v3 references checked on 2026-12-20 document bearer-token application authentication and the search, details, credits, and similar-film endpoints: https://developer.themoviedb.org/docs/authentication-application ; https://developer.themoviedb.org/reference/search-movie ; https://developer.themoviedb.org/reference/movie-details ; https://developer.themoviedb.org/reference/movie-credits ; https://developer.themoviedb.org/reference/movie-similar . Details supports `append_to_response=credits`, allowing the details operation to fetch its director data in one request.

## Goals / Non-Goals

**Goals:** Supply typed, provider-independent movie facts to later CAP-001 orchestration; bound every network call and result set; preserve unknown facts and safe failure categories; prove behavior offline.

**Non-Goals:** Expose a route, define the final movie answer schema, execute model-selected calls, select one ambiguous match, or produce prose from movie facts. A live TMDB check is deferred to CAP-001's controlled integration stage.

## Decisions

1. **One product service, no generic tool framework.** Add `app/services/movie_data.py` with `MovieDataService` and immutable summary/details values. It owns input validation, the three operations, a small private HTTP request helper, and response normalization. The service takes an `httpx.Client` through construction so tests can use `httpx.MockTransport`; a production factory uses the validated settings. A separate transport interface or repository would have one caller and one implementation without changing behavior. `app/core/config.py` remains the only configuration reader. This service is internal and has no API router.

2. **Fixed upstream and one request per operation.** The enabled configuration uses `TMDB_ENABLED`, `TMDB_BASE_URL` fixed to `https://api.themoviedb.org/3`, `TMDB_READ_ACCESS_TOKEN` as `SecretStr`, and `TMDB_TIMEOUT_SECONDS` defaulting to 5.0. Reject any other enabled base URL, missing token, or non-positive/non-finite timeout. The client sends `Authorization: Bearer` in a header, never a URL parameter, and makes one synchronous attempt with no retry. Search calls `/search/movie` with `query`, optional `primary_release_year`, `include_adult=false`, `page=1`, and fixed `en-US`; details calls `/movie/{id}?append_to_response=credits`; similar calls `/movie/{id}/similar?page=1`. All URLs are built from fixed paths and validated IDs; no model-supplied URL is accepted. Alternatives of configurable hosts and automatic retries add credential/latency risk without a CAP-001 need.

3. **Normalize only supported facts.** Search and similar consume the first results page and return the first ten valid entries in provider order; do not silently skip a corrupt entry among the selected ten. `MovieSummary` holds ID, title, optional release date and overview. `MovieDetails` adds optional runtime, rating, vote count, overview, genre names, and director names from credits. A missing optional value stays `None`, while a valid explicit zero remains zero; absent collections remain empty. Require a positive integer ID and nonblank title in every returned item. No source URL or similarity explanation is invented. A later change may use the ID to build a TMDB link and may decide how many suggestions to display. The alternatives of exposing raw TMDB dictionaries or parsing every provider field would leak provider shape or expand scope.

4. **Fail safely at the internal boundary.** Use one typed `MovieDataError` with stable categories `invalid_input`, `not_found`, `authentication`, `rate_limit`, `timeout`, `unavailable`, and `invalid_response`, each with a fixed message. Disabled use fails before client creation. Map 401/403 to authentication, 429 to rate_limit, a movie 404 to not_found, timeouts to timeout, 5xx/transport errors and other HTTP failures to unavailable, malformed JSON or required fields to invalid_response. Never attach upstream bodies, request URLs, bearer tokens, or exception text. The later route change owns mapping these internal categories to the published HTTP error envelope.

5. **Offline tests and documentation land with behavior.** Update `.env.example`, move `httpx` into runtime dependencies and lock, and cover settings validation/masking plus mocked HTTP requests for all three operations. Test the exact path/query/header, at-most-one attempt, empty/ambiguous/partial/malformed data, and each safe error category. Run Ruff and the full isolated PostgreSQL suite to protect the existing Research and health baseline. No live credential is needed in this change.

## Risks / Trade-offs

- **TMDB data may be incomplete or inconsistent** → Preserve unknowns, reject invalid identity fields, and keep the first-page cap explicit.
- **A future product request could require localized facts** → Keep `en-US` fixed in this slice; a later product spec can add a validated language input if needed.
- **One synchronous TMDB call still occupies a worker thread** → Enforce a five-second per-call deadline and no retries; the later orchestration change must impose a shorter overall budget across calls.
- **The TMDB credentials or upstream body could leak through errors or diagnostics** → Mask the token in settings and expose only fixed safe error messages; test both paths.

## Migration Plan

No schema or public API migration. The new TMDB settings default to disabled, so existing deployments continue to serve Research and health without a TMDB token. The code can be deployed dormant; the later movie route enables use only after its contract and budget are accepted. Reversion removes internal code and settings without stored-data changes.
