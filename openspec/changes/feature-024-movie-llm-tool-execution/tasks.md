# Tasks

## 1. Validate and execute one selected search

- [ ] 1.1 Add the fixed `search_movies` tool declaration, strict argument validation, and safe execution errors in the research service; verify blank/long questions, unknown tools, malformed or oversized JSON, wrong fields/types, and multiple selected calls cause zero TMDB requests in focused tests.
- [ ] 1.2 Implement direct-text and one-search paths with correlated continuation and an internal result containing final text plus observed candidates; verify the scripted fake records the exact two-round call/result order and a direct response makes no TMDB request.
- [ ] 1.3 Document the internal service contract and limits for later Movie Research integration; verify the documented examples match the deterministic service tests.

## 2. Bound work and preserve failures

- [ ] 2.1 Add the bounded real-client construction path: maximum 500 output tokens, model timeout at most ten seconds, movie-data timeout at most five seconds, and resource cleanup; verify settings clamping and client closure with offline mocks.
- [ ] 2.2 Stop on a second-round call, empty final text, provider error, or movie-data error without an extra external call; verify safe categorized failures and absence of raw arguments, payloads, URLs, and credentials in focused tests.
- [ ] 2.3 Run Ruff, offline LLM/Movie Data and service tests, the isolated full pytest suite, and OpenSpec strict validation; record commands, results, and any live gate marked `NOT_RUN` in this file before archive.

## Workflow follow-up

- Archive after all tracked tasks pass and the project's commit review gates are satisfied.
