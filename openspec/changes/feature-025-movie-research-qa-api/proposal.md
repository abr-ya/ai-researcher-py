# Proposal

## Why

CAP-001 Movie Research v0.1 has completed its data slice (`feature-022`), the public
title-search route (`feature-023`), and the internal one-tool execution slice
(`feature-024`). What the product still promises — and what stage M4 of the
[CAP-001 v0.1 backlog](../../docs/capabilities/cap-001-movie-research-v0.1-backlog.md) owns —
is the actual question-and-answer capability: a client asks a free-form question, the model
selects from the approved movie tools across a bounded sequence of rounds, and the service
returns an answer grounded in the observed TMDB data with verifiable sources. Without it the
route answers only with title candidates, the CAP-001 v0.2 demo UI stays gated, and the
platform LLM path has no product consumer of tool calling.

## What Changes

- Add a public Q&A route `POST /api/v1/movie-research/query` next to the existing
  title-search route. The body is `{"query": "..."}` (nonblank, at most 500 characters, no
  unsupported fields); the route is under the existing versioned API key policy. The
  title-search contract at `POST /api/v1/movie-research` is unchanged.
- On success the route answers `200` with `{"answer": "...", "sources": [...]}`. `answer`
  is the final model text in the language of the question; `sources` is a flat ordered list
  with **one entry per movie the executed tools actually returned** — `tool`, `movie_id`,
  `title`, and `release_date` when reported — with no invented films, facts, or links. A
  call returning no movies contributes no entry. `trace`, `usage`, and cost fields
  are deliberately not added here; they belong to M5 (`MOV-011`–`MOV-013`) and will be added
  as compatible new fields.
- Extend the internal execution capability from the one-search round trip to a bounded
  multi-round loop over the three approved tools: `search_movies`, `get_movie_details`,
  `get_similar_movies`. Every selected call is validated (name, strict JSON object of at
  most 4096 bytes, strict argument schema) before any TMDB request; results travel back to
  the model under the matching call identifier.
- Fix the execution budgets agreed for `MOV-010` after reconciliation (2026-12-20): at most
  **4 model generations**, **3 tool calls**, and a **45-second total deadline** per request,
  on top of the existing per-call clamps (10 s per model call, 5 s per TMDB call, 500 output
  tokens per generation, no retries). With one call per generation and the final generation
  reserved for the answer, four generations structurally cap execution at three calls; the
  explicit call budget is a redundant guard. A request that exceeds any budget stops with a
  safe failure.
- Safe failure mapping at the route: an invalid query is the published `422` validation
  envelope before any external call; a missing key is `401`; every execution, provider, or
  movie-data failure is `503` `service_unavailable` with the fixed message and no upstream
  detail.
- The answer must honor the `MOV-009` grounding rules: answer in the user's language from
  retrieved facts, at most three explained similar films, a simple two-film comparison from
  retrieved facts, links only from returned movie IDs, unknown facts stated as unknown.
- The controlled live slice of `MOV-010` is the final gate of this change: one bounded live
  model + TMDB request with approved development credentials and budget, never in CI. If
  credentials or budget are not available, the gate is recorded `NOT_RUN` and a deferred
  row is created in `docs/manual-testing-backlog.md`; the change archives with that record
  and M4 counts as code-complete, but the Q&A release — and with it the start of the v0.2
  demo UI — stays gated on the deferred row being run.

## Capabilities

### New Capabilities

_(none — both touched capabilities already exist)_

### Modified Capabilities

- `movie-tool-execution`: the one-search, two-generation bound becomes the three-tool,
  four-generation, three-call, 45-second bounded loop with per-call validation and correlated
  results; grounding rules for the final answer are added.
- `movie-research-api`: a new Q&A requirement set covers the `/movie-research/query` route,
  its request validation, the grounded answer with sources, and the safe error mapping; the
  title-search requirements and compatibility guarantees are unchanged.

## Impact

- **Layers:** `api` (new route, schemas, error mapping), `research` (execution-loop
  extension of the movie tool service), `docs` (`docs/api-contract.md` request/response and
  error sections; `README.md` usage). No `db`, `auth`, `deploy`, or `ci` changes: no
  migration, the existing API-key dependency covers the new route, and CI gains only tests.
- **Code:** `app/services/movie_tool_execution.py` (multi-round loop, three tool
  declarations, budget clock), `app/api/v1/movie_research.py` and
  `app/schemas/movie_research.py` (query route and response schema), plus new/extended test
  modules with the scripted fake provider and mocked TMDB transport.
- **Dependencies:** none new — the LLM contract (`feature-021`) and movie-data service
  (`feature-022`) already provide everything the loop needs.
- **Compatibility:** existing Research CRUD, health, error behavior and the title-search
  route are unchanged; new response fields in M5 will be additive. The Q&A route fails
  closed with `503` while `LLM_ENABLED` or `TMDB_ENABLED` is off, so the default deployment
  is unaffected.
- **Out of scope:** `trace`/`usage`/`cost` fields (M5), saved Q&A history or any new table,
  web search, background workers, the v0.2 demo UI and its gateway, and any change to the
  title-search contract.
