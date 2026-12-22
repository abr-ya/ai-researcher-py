# Tasks

## 1. Observe the bounded execution

- [x] 1.1 Add request-local event and usage collection to the Movie execution loop, counting started model and approved tool attempts at their call boundaries; verify direct-answer, one-tool and multi-round cases in `tests/test_movie_tool_execution.py`, including event order and nonnegative timing.
  - Implemented 2026-12-21: the request-local `_ExecutionRecorder` collects request/model/tool/completion events with one-based sequences, counts a model attempt immediately before each provider call and a tool attempt only when an approved call is about to start, and measures nonnegative durations; the direct-answer, one-tool and multi-round order cases are covered by the new tests. Suite execution is deferred to `manual-011`.
- [x] 1.2 Aggregate each completed generation's reported input/output counts independently, retaining `null` for omitted or invalid values and zero for reported zero; verify mixed known/unknown, malformed, zero, and multiple-generation cases in `tests/test_movie_tool_execution.py`.
  - Implemented 2026-12-21: `_reported_tokens` treats a negative, boolean or non-integer count as unknown, `_merged_total` keeps a total `null` once any completed generation omits or invalidates it, and an observed zero sums like any count; the summed, omitted, zero, boolean and negative cases are covered. Suite execution is deferred to `manual-011`.
- [x] 1.3 Preserve safe partial observations on provider, movie-data, invalid-tool and budget failures without changing existing exception categories or retry limits; verify one bounded diagnostic record per failed execution and the absence of prompt, raw arguments, upstream text and credentials in `tests/test_movie_tool_execution.py`.
  - Implemented 2026-12-21: a failure records the failed operation event plus one terminal failure event, emits exactly one bounded diagnostic record built from fixed vocabularies, counts, timing and approved tool names only, and re-raises the existing categorized error unchanged; provider, movie-data, invalid-tool and budget cases with secret-looking prompts, arguments and upstream bodies are covered. Suite execution is deferred to `manual-011`.

## 2. Publish the additive Q&A response

- [x] 2.1 Add typed `trace` and `usage` fields to the successful Q&A response while preserving `answer`, `sources`, auth, and fixed 503 errors; verify response bodies, absent-key behavior and OpenAPI schemas in `tests/test_movie_research_api.py`.
  - Implemented 2026-12-21: `MovieTraceEventRead` and `MovieUsageRead` join the wire format, `MovieQueryResponse` requires `trace` and `usage`, and the route maps them while the failure envelope and authorization stay untouched; response-body, summed-usage and OpenAPI-property tests are written. Suite execution is deferred to `manual-011`.
- [x] 2.2 Update the Q&A success example and field semantics in `docs/api-contract.md`, including the unknown-token rule and unchanged failure envelope; verify the example matches the response schema and `tests/test_movie_research_api.py` covers its shape.
  - Implemented 2026-12-21: the published example carries the additive fields, the semantics state the unknown-token rule, the sanitized trace contents and the unchanged 503 envelope, and the example is validated against `MovieQueryResponse` by test. Suite execution is deferred to `manual-011`.

## 3. Integration gate

- [x] 3.1 Run `uv run ruff check .`, `openspec validate feature-026-movie-trace-usage --strict`, and `git diff --check`; record actual results and confirm no `cost` field, migration, frontend or deployment change entered this feature. The offline Movie/LLM test runs and the isolated full pytest suite are **deferred** to `manual-011-local-suite-feature-026` (owner decision, 2026-12-21): this Windows host has no Docker/WSL runtime yet — the gap tracked by `ops-014` — so the suite first executes in CI on this change's pull request and locally once Docker is installed.

## Workflow follow-up

- After implementation, review and archive the change under `docs/openspec-workflow.md`; set its backlog row to `Done` in the archive commit.
- `manual-011-local-suite-feature-026` in `docs/manual-testing-backlog.md` records the deferred local suite run; update its status after the Docker installation (`ops-014`) and never record it as complete without a run.

## Verification

The offline Movie/LLM test runs and the isolated full pytest suite did not execute on this
host: the Windows 11 workstation has no Docker or WSL runtime yet — the gap tracked by
`ops-014` — so per the owner's decision of 2026-12-21 they are deferred to
`manual-011-local-suite-feature-026` and first execute in CI on this change's pull request.
Everything below actually ran on 2026-12-21 on this host.

| Command | Result |
|---|---|
| `uv run ruff check .` | `All checks passed!` — over the service, schemas, route and both test files |
| `uv run ruff check . --fix` | one import-order fix applied in `tests/test_movie_research_api.py`, re-run clean |
| `openspec validate feature-026-movie-trace-usage --strict` | valid — after trimming the >500-character MODIFIED requirement text that arrived with the proposal commit in `specs/movie-research-api/spec.md`; before the trim the strict validation failed on that warning |
| `git diff --check` | clean — no whitespace error |
| offline smoke (throwaway script outside the repository, 2026-12-21) | 4/4 — multi-round trace order and usage sums; one bounded safe diagnostic record on failure with no prompt, argument, token or upstream leak; the additive route wire fields and the untouched fixed 503 envelope through `TestClient`; OpenAPI schema properties and the published example validating against `MovieQueryResponse` |
| `uv run pytest` (offline Movie/LLM files and the full suite) | **NOT_RUN locally — deferred to `manual-011`**; first executes in CI on this change's pull request, then locally after the Docker installation (`ops-014`) |
| scope confirmation over `git status` / `git diff` | only `app/services/movie_tool_execution.py`, `app/schemas/movie_research.py`, `app/api/v1/movie_research.py`, `docs/api-contract.md`, the two test files and this change's own artifacts changed — no `cost` field in the response schemas, no migration, no frontend and no deployment change entered this feature |
