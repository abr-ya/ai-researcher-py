# Tasks

## 1. Bounded multi-round execution loop

- [ ] 1.1 Extend the execution service from the one-search round trip to the sequential loop over the three approved tools (`search_movies`, `get_movie_details`, `get_similar_movies`): fixed tool declarations, strict per-tool argument schemas, per-call validation before any TMDB request, and rejection of multiple calls in one response. Verify with the scripted fake provider: a multi-round script (search → details → similar → final text), direct answers, and every invalid-call case (unsupported name, malformed JSON, oversize arguments, schema failures, parallel calls) fail safely with no movie-data request.
- [ ] 1.2 Enforce the agreed budgets in the loop: at most 4 generations, 3 tool calls, and a 45-second total deadline on a monotonic clock, with the remaining-time check before each external call, the existing per-call clamps, and no retries. The 3-call counter is the explicit redundant guard for the structural bound (one call per generation, final generation reserved for the answer). Verify with scripted scripts that the 5th generation, the 4th tool call, and a deadline too small for the next call each stop with a safe limit failure and no extra external call.
- [ ] 1.3 Build the grounded result: the system instruction with the `MOV-009` grounding rules (language of the question, only returned facts, unknowns stated, at most three similar films, two-film comparisons, no invented links), bounded tool-result payloads back to the model, and `sources` constructed programmatically as one flat entry per movie an executed tool actually returned, in execution order. Verify with scripted tests that sources list exactly one entry per returned movie in execution order, that a search returning no movies contributes no entry, and that sources stay empty for a direct answer.

## 2. Public Q&A route

- [ ] 2.1 Add `POST /api/v1/movie-research/query` with the `query` request schema (nonblank, at most 500 characters, no unsupported fields), the `{"answer", "sources"}` response schema, and the request-scoped execution service dependency that fails closed when the LLM or TMDB access is disabled. Verify with TestClient tests: `200` grounded answer and sources, `200` direct answer with `sources: []`, `422` validation envelope before any external call, `401` without the key, and `503` with the fixed `service_unavailable` message for disabled dependencies, provider, movie-data, and execution failures including exhausted budgets.
- [ ] 2.2 Document the route in `docs/api-contract.md` (request, response with examples, error behavior, the M5 note that `trace`/`usage`/`cost` arrive as additive fields) and in `README.md` usage. Verify the published OpenAPI shows the new path with its schemas and that the title-search route, Research CRUD, and health contracts are unchanged in the document and the schema output.

## 3. Integration verification and the live gate

- [ ] 3.1 Run `uv run ruff check .` and the full isolated PostgreSQL suite (`TEST_DATABASE_URL` with `docker/compose.test.yml`), and record both results plus Research/health/title-search regression evidence in this file.
- [ ] 3.2 Run the controlled live slice of `MOV-010` outside the suite and CI: one bounded model + TMDB request with approved development credentials and budget, proving actual model-selected tool calls end-to-end. Record SHA, date, base URL, and redacted evidence below. If credentials or budget are unavailable, record the gate as `NOT_RUN` and create a deferred row in `docs/manual-testing-backlog.md` for it — never record the gate as complete without a run.

## Workflow follow-up

- Archive and mark the backlog row `Done` only after implementation review, the per-stage commit approvals, and the live-gate record. A `NOT_RUN` record is acceptable for archiving **together with** the created manual-testing backlog row; it closes the change and counts M4 as code-complete, but the Q&A release — and with it the start of the v0.2 demo UI — stays gated on that manual row being run.
- After archiving, M5 (`MOV-011`–`MOV-013`: trace, usage, cost) is the next CAP-001 candidate under the one-active-change rule.
