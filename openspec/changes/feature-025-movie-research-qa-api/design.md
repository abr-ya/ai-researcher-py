# Design

## Context

`feature-024` delivered the internal execution slice: one `search_movies` round trip, at
most two generations, per-call clamps of 10 s (model) and 5 s (TMDB), 500 output tokens,
strict argument validation, and a factory owning both clients. The public surface is still
only the title-search route of `feature-023`. The LLM contract (`feature-021`) already
transports tool declarations, ordered continuation messages, and untrusted raw calls; the
movie-data service (`feature-022`) already offers the three approved operations. This change
joins them into the Q&A capability that M4 (`MOV-009`/`MOV-010`) requires.

Owner decisions accepted for this change (2026-12-20): the Q&A route is the separate
subpath `POST /api/v1/movie-research/query`; `MOV-009` and `MOV-010` ship as one change.
The budgets were reconciled the same day: 4 model generations with 3 tool calls and a
45-second total deadline — one call per generation and the last generation reserved for
the final answer already cap execution at three calls, so the earlier 6-call figure was
unreachable and was corrected to 3. Sources are one flat entry per returned movie, and a
live-gate `NOT_RUN` defers the check to the manual-testing backlog while keeping the Q&A
release gated on it.

## Goals / Non-Goals

**Goals:** A public Q&A route answering a free-form question with a grounded answer and
verifiable sources; a bounded multi-round execution loop over the three approved tools with
agreed numeric budgets; safe failures at every boundary; fully offline tests; one recorded
live validation gate.

**Non-Goals:** `trace`/`usage`/`cost` response fields (M5, additive later), saved Q&A
history or new tables, web search, background workers, the v0.2 demo UI and gateway,
language selection as an explicit request field, and any change to the title-search
contract.

## Decisions

1. **Evolve the one execution service, no new orchestration layer.** The bounded loop lives
   in `app/services/movie_tool_execution.py` as the natural extension of the existing
   service: same construction (`provider`, `movie_data`, clamped deadlines), same error
   taxonomy, extended to several rounds. A separate orchestrator module would have exactly
   one caller and duplicate the argument-validation and continuation machinery. The loop is
   a plain `while` over the budget state — no agent framework, no async, consistent with the
   stage boundary against LangGraph.

2. **Fixed tool set and strict per-tool schemas.** The three approved tools are declared
   once as `LLMToolDefinition` values: `search_movies(title, year?)`, `get_movie_details(movie_id)`,
   `get_similar_movies(movie_id)`. Each raw call is validated before any TMDB request:
   approved name, strict JSON object of at most 4096 bytes without `NaN`/`Infinity`, then a
   strict Pydantic model (`extra="forbid"`, explicit `null` rejected) per tool. Multiple
   calls in one response are rejected as a limit failure — sequential rounds only, which
   keeps the budget arithmetic exact and the threadpool footprint predictable.

3. **Agreed budgets with a monotonic clock.** Per invocation: at most 4 generations, at most
   3 executed tool calls, 45 s total wall clock measured with `time.monotonic()` started
   before the first generation. With one call per generation and the final generation
   reserved for the answer, the generation budget structurally caps execution at three
   calls; the explicit call counter is kept as a redundant guard so the invariant holds
   even if the loop structure changes later. Before each external call the remaining
   budget must cover the call's per-call clamp (10 s model, 5 s TMDB); otherwise the loop
   stops with a limit failure instead of starting a call it cannot finish. Per-call clamps
   stay as in `feature-024` (the factory already clamps the settings), output tokens stay
   capped at 500 per generation, and there are no retries. These are the approved `MOV-010`
   numbers after the 2026-12-20 reconciliation; the backlog's earlier 6/12/60 s suggestions
   were rejected as unapproved defaults, and the intermediate 6-call figure was dropped as
   unreachable under the 4-generation bound.

4. **Grounding by system instruction and by construction.** The system instruction tells
   the model: answer in the language of the question, use only returned facts, state
   unknowns as unknown, at most three similar films, comparisons of at most two films, no
   invented titles, identifiers, or links. The server does not trust this: `sources` are
   built programmatically with **one flat entry per movie an executed tool actually
   returned** — tool name, `movie_id`, title, `release_date` — in execution order, so a
   hallucinated film cannot appear in `sources` even if the answer text mentions one.
   A call that returns no movies (an empty search) contributes no entry — the source list
   records observed facts, not call bookkeeping — and the answer is expected to state the
   films as unknown. Tool results sent back to the model stay bounded: the same
   summary snippet shape as today plus a details/similar payload capped to the ten-entry
   provider bound.

5. **Route shape and error mapping.** `POST /api/v1/movie-research/query` reuses the
   existing router, API-key dependency, and request-scoped factory pattern: one execution
   service per request, closed in `finally`. Request validation is Pydantic (`query`
   1–500 after trim, `extra="forbid"`) answered as the published `422` envelope; a missing
   key is `401`; every `MovieToolExecutionError`, `LLMProviderError`, and `MovieDataError`
   — including disabled `LLM_ENABLED`/`TMDB_ENABLED` and exhausted budgets — is the
   existing `503` `service_unavailable` fixed message. No new error codes, no upstream
   detail. The response schema adds `answer` and `sources` only, so M5 can add fields
   without breaking clients.

6. **Offline tests, one recorded live gate.** The loop is tested with the scripted
   `FakeLLMProvider` (deterministic call scripts per round) and `httpx.MockTransport` for
   TMDB, covering: the happy multi-round path, direct answers, all three tools, argument
   validation, each budget edge (5th generation, 4th call, deadline exhaustion),
   provider/movie-data failures, and source construction including the empty-search case.
   Route tests use the TestClient with dependency overrides. The live slice is a manual
   gate outside the suite and CI: one bounded request with approved development
   credentials and budget, recorded in the tasks file with SHA, date, and redacted
   evidence. If credentials or budget are unavailable it is recorded `NOT_RUN` **and** a
   deferred row is created in `docs/manual-testing-backlog.md`; the change archives with
   that record, M4 counts as code-complete, and the Q&A release — including the start of
   the v0.2 UI — stays gated on the deferred row being run.

## Risks / Trade-offs

- **Model tool-call reliability through the polza gateway is UNKNOWN** (ADR 0002) → the
  live gate exists precisely to measure it; if it cannot run, it is recorded `NOT_RUN` with
  a deferred manual-testing row, and a follow-up decision is required before the Q&A
  release, while the offline contract and the archive stay valid.
- **45 s holds a worker thread for one request** → the budgets bound it absolutely, the
  title-search and Research routes are unaffected, and threadpool capacity stays a recorded
  platform unknown (audit §5), measured when concurrency matters.
- **A grounded `sources` list cannot prove the answer text itself is grounded** → the
  system instruction constrains the model, and later UI/acceptance (MOV-014) inspects
  answers against sources; full citation enforcement is out of scope for v0.1.
- **Answer language follows the question implicitly** → no explicit language field is
  offered; if clients need to force a language, that is a later compatible addition.
- **The 4/3/45 budgets trade answer richness for safety** → the numbers are deliberately
  conservative for v0.1. If the quality of answers draws complaints, raising the generation
  and tool-call budgets is the first lever to evaluate — but that evaluation needs real
  usage feedback through the v0.2 demo UI, so it is a post-UI decision, not v0.1 tuning;
  do not lose this lever when reading the budgets as fixed.
