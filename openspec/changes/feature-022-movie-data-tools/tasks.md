# Tasks

## 1. Runtime setup and configuration

- [ ] 1.1 Move `httpx` to runtime dependencies, update `uv.lock`, and verify `uv sync --locked --no-dev` installs the production image's dependency set.
- [ ] 1.2 Add disabled-by-default TMDB settings to `app/core/config.py`, document every `TMDB_*` variable in `.env.example`, and verify `uv run pytest tests/test_config.py -q` covers absent, valid, invalid, and masked-token configurations.

## 2. Safe TMDB boundary and search

- [ ] 2.1 Add the internal service's fixed-origin HTTP request helper and stable safe failure categories; verify mocked-transport tests for disabled access, bearer header, exact path, one attempt, 401/403, 429, 5xx, timeout, transport failure, and no secret or upstream-body leak.
- [ ] 2.2 Implement `search_movies` with input checks and bounded normalized summaries; verify mocked-transport tests for title/year query, blank/invalid input before network I/O, ordered ambiguous results, empty results, missing optional fields, and malformed JSON/items.

## 3. Details and similar-film operations

- [ ] 3.1 Implement `get_movie_details` with appended credits and optional facts; verify mocked-transport tests for director extraction, explicit zero versus unknown, missing credits, invalid ID, missing film, and malformed identity fields.
- [ ] 3.2 Implement `get_similar_movies` with the first-page ten-item bound; verify mocked-transport tests for ordered suggestions, empty and partial results, invalid ID, and malformed items without fabricated explanations.

## 4. Integration verification

- [ ] 4.1 Run `uv run ruff check .` and the full isolated PostgreSQL suite (`TEST_DATABASE_URL` with `docker/compose.test.yml`), and record both results plus Research/health regression evidence in this file.

## Workflow follow-up

- Archive and mark the backlog row `Done` only after implementation review and the repository's per-stage commit approvals.
- Plan the next CAP-001 change for the public movie endpoint, model-selected tool loop, and grounded answer under the one-active-change rule.
