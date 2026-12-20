# Design

## Context

See `proposal.md` for motivation and `specs/movie-research-api/spec.md` for the HTTP contract. `app/services/movie_data.py` already validates search inputs, performs one bounded TMDB request, returns normalized `MovieSummary` values, and raises categorized safe `MovieDataError`. The versioned router already applies `X-API-Key`; application error handlers already shape HTTP 422 and 503. No movie route or movie API schema exists.

## Goals / Non-Goals

**Goals:** Expose the existing search operation through a stable HTTP contract with one request-scoped TMDB client; preserve the current API security and error shape.

**Non-Goals:** A model call, generated answer, automatic selection among search hits, details/similar results, database use, or a new provider abstraction.

## Decisions

1. **Use title search as the first public mode.** The request is `{title, year?}` and the response is `{items:[{movie_id,title,release_date,overview}]}`. This expresses what the current service can actually deliver. The ADR's `{query}` and answer/trace example is explicitly draft material for later model-driven work. A later change may add a query mode but must preserve this published title-search contract or explicitly propose a breaking change.
2. **Mount a resource router and delegate directly to `MovieDataService`.** Add `app/api/v1/movie_research.py` and include it in `app/api/v1/router.py`. The route parses and shapes HTTP; the existing service owns movie-data rules and transport. A dependency uses `get_settings`, constructs the service lazily, yields it, and closes it after the request. This lets tests replace the dependency and keeps no global HTTP client or database session.
3. **Validate the wire body with Pydantic.** Add request/response models in `app/schemas/movie_research.py`: trimmed nonblank title of at most 255 characters, integer year in 1000–9999, forbidden extras, and explicit nullable optional facts. Preserve the normalized result order; do not ask TMDB for a second page or enrich candidates.
4. **Map every `MovieDataError` to the existing HTTP 503 contract.** This includes disabled configuration, auth/rate-limit/upstream failure, timeout, and invalid upstream data. Return only `Service temporarily unavailable`, which the existing error handler maps to `service_unavailable`. Field validation remains HTTP 422. Do not log the provider exception or upstream values. A later change can specify finer status mapping if clients need it.
5. **Keep the endpoint available but fail closed when TMDB is disabled.** The default configuration remains disabled, and only the movie route constructs a TMDB client. An invalid body makes no upstream request. Existing endpoints remain available without a TMDB credential. Production enablement and live verification are separate release steps.

## Risks / Trade-offs

- [The route name suggests full research while this release only searches] → Document the title-search mode and response clearly in OpenAPI and `docs/api-contract.md`; no `answer` field is returned.
- [All upstream failures look identical to API clients] → Preserve safe internal categories and test each mapping; refine the public contract in a later spec delta if needed.
- [Synchronous request occupies one server thread during TMDB I/O] → Use the existing finite TMDB timeout and exactly one upstream call; no retry or multi-step loop.

## Migration Plan

No database migration or backfill. Deploy only through the existing verified release workflow after implementation and explicit release authorization. Rollback uses the previous image digest; no persisted data needs conversion.
