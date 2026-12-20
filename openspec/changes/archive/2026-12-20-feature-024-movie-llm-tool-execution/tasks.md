# Tasks

## 1. Validate and execute one selected search

- [x] 1.1 Add the fixed `search_movies` tool declaration, strict argument validation, and safe execution errors in the research service; verify blank/long questions, unknown tools, malformed or oversized JSON, wrong fields/types, and multiple selected calls cause zero TMDB requests in focused tests.
- [x] 1.2 Implement direct-text and one-search paths with correlated continuation and an internal result containing final text plus observed candidates; verify the scripted fake records the exact two-round call/result order and a direct response makes no TMDB request.
- [x] 1.3 Document the internal service contract and limits for later Movie Research integration; verify the documented examples match the deterministic service tests.

## 2. Bound work and preserve failures

- [x] 2.1 Add the bounded real-client construction path: maximum 500 output tokens, model timeout at most ten seconds, movie-data timeout at most five seconds, and resource cleanup; verify settings clamping and client closure with offline mocks.
- [x] 2.2 Stop on a second-round call, empty final text, provider error, or movie-data error without an extra external call; verify safe categorized failures and absence of raw arguments, payloads, URLs, and credentials in focused tests.
- [x] 2.3 Run Ruff, offline LLM/Movie Data and service tests, the isolated full pytest suite, and OpenSpec strict validation; record commands, results, and any live gate marked `NOT_RUN` in this file before archive.

## Workflow follow-up

- Archive after all tracked tasks pass and the project's commit review gates are satisfied.


## Verification

| Check | Result |
|---|---|
| 1.1 input and argument validation | `uv run pytest tests/test_movie_tool_execution.py -q` — `67 passed`: blank/long/non-string questions and 500-character boundary; 17 invalid selected calls (unknown tool, malformed JSON, non-object JSON, NaN, missing/blank/long title, extra field, wrong title type, string/fraction/boolean/null year, year 999 and 10000, >4096-byte arguments) and 2 calls all answer fixed categories with zero TMDB requests; raw arguments are not echoed; `limit_reached` for 2 calls proves zero search |
| 1.2 direct and one-search paths | `67 passed` includes: direct text returns the text with empty candidates and zero TMDB requests, server model/limit/temperature and trimmed question recorded, only `search_movies` offered; one valid call executes one `/search/movie` request and returns the two normalized `MovieSummary` candidates in order; continuation holds the original call with `call_1` and exact compact JSON; title-only omits `primary_release_year`; 250-char title is truncated to 200 in tool JSON and `overview` is absent while full candidates keep it |
| 2.1 limits and cleanup | `67 passed` includes: factory clamps 30/20-second settings to 10/5, keeps 4/2, caps 2000 output tokens to 500 while keeping 300; service caps 800 to 500; factory closes provider when movie-data construction fails and when movie data is disabled, and rejects disabled LLM before creating movie data; context manager closes provider and movie-data on success and failure; fake provider without close still cleans up movie data |
| 2.2 bounded failures | `67 passed` includes: second-round tool call is `limit_reached` after exactly two generations and one search; blank final text is a safe `invalid_response`; every `LLMErrorCategory` propagates on the first generation with zero searches and `TIMEOUT` on the second with no third call; authentication/rate-limit/unavailable/not-found/malformed JSON/malformed payload/timeout/transport movie-data failures propagate before the final generation with one search and no raw detail; all error messages are fixed and free of raw arguments, tokens and upstream data |
| 1.3 documentation | `docs/architecture/movie-tool-execution.md` added (contract, limits table, tool schema, system instruction, flow, error categories, factory cleanup); linked from `README.md` and `AGENTS.md`; `test_the_documented_examples_match_the_service_outputs` checks the exact tool JSON, final text, question, system instruction, error messages and limits against the tests |
| 2.3 lint | `uv run ruff check .` — `All checks passed!` |
| 2.3 full isolated suite | `TEST_DATABASE_URL=... docker/compose.test.yml` (`postgres:17-alpine`, 5433) `uv run pytest -q` — `660 passed in 26.83s` |
| 2.3 OpenSpec | `openspec validate feature-024-movie-llm-tool-execution --strict` — valid; `remaining: 0` after the checkbox updates |
| live model+TMDB gate | `NOT_RUN` — out of scope for this internal slice; CAP-001 MOV-010/M6 owns the deliberate, budgeted live tool-call check. No paid provider call was made and no API credential was used |
