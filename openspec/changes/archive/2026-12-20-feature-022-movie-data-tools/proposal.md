# Proposal

## Why

CAP-001 needs trustworthy movie facts before the LLM can choose tools and compose a grounded answer. The accepted architecture makes the tool-capable LLM boundary available, but the service has no TMDB integration or movie data operations. Build the bounded movie-data slice first so the later product endpoint can reuse verified results.

## What Changes

- Add a TMDB-backed internal movie-data capability with `search_movies`, `get_movie_details`, and `get_similar_movies` operations and stable normalized results. Preserve missing fields as unknown and empty result sets as empty; do not fabricate matches.
- Add a synchronous TMDB HTTP client with an official fixed HTTPS origin, bearer-token authentication, finite timeout, no automatic retries, safe failure categories, and deterministic mocked-transport tests.
- Add disabled-by-default `TMDB_*` settings through the existing settings object and document them in `.env.example`.
- Add offline fixtures and focused tests for valid, empty, ambiguous, partial, malformed, unauthorized, rate-limited, server-error, and timeout responses.

Out of scope: `POST /api/v1/movie-research`, LLM prompts or orchestration, the tool allowlist and model-argument validation, grounded answer generation, trace/usage/cost, a live TMDB or LLM call, persistence, search-provider selection, and deployment. The later CAP-001 change owns the public contract and live acceptance.

## Capabilities

### New Capabilities

- `movie-data`: Internal, normalized TMDB movie search, details, and similar-film operations with bounded access and safe failures.

### Modified Capabilities

- `application-configuration`: Declare and validate disabled-by-default TMDB settings and mask the TMDB credential.

## Impact

- **Layer: research.** Add the product-specific movie-data service in `app/services/` and extend `app/core/config.py`; add offline tests and fixtures. No ORM or migration.
- **Layer: docs.** Document configuration and the internal result/error contract. No public API, auth, Research, health, deployment, or CI contract changes.
