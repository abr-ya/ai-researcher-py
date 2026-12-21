# Tasks

## 1. Observe the bounded execution

- [ ] 1.1 Add request-local event and usage collection to the Movie execution loop, counting started model and approved tool attempts at their call boundaries; verify direct-answer, one-tool and multi-round cases in `tests/test_movie_tool_execution.py`, including event order and nonnegative timing.
- [ ] 1.2 Aggregate each completed generation's reported input/output counts independently, retaining `null` for omitted or invalid values and zero for reported zero; verify mixed known/unknown, malformed, zero, and multiple-generation cases in `tests/test_movie_tool_execution.py`.
- [ ] 1.3 Preserve safe partial observations on provider, movie-data, invalid-tool and budget failures without changing existing exception categories or retry limits; verify one bounded diagnostic record per failed execution and the absence of prompt, raw arguments, upstream text and credentials in `tests/test_movie_tool_execution.py`.

## 2. Publish the additive Q&A response

- [ ] 2.1 Add typed `trace` and `usage` fields to the successful Q&A response while preserving `answer`, `sources`, auth, and fixed 503 errors; verify response bodies, absent-key behavior and OpenAPI schemas in `tests/test_movie_research_api.py`.
- [ ] 2.2 Update the Q&A success example and field semantics in `docs/api-contract.md`, including the unknown-token rule and unchanged failure envelope; verify the example matches the response schema and `tests/test_movie_research_api.py` covers its shape.

## 3. Integration gate

- [ ] 3.1 Run `uv run ruff check .`, the relevant offline Movie/LLM tests, the isolated full pytest suite, `openspec validate feature-026-movie-trace-usage --strict`, and `git diff --check`; record actual results and confirm no `cost` field, migration, frontend or deployment change entered this feature.

## Workflow follow-up

- After implementation, review and archive the change under `docs/openspec-workflow.md`; set its backlog row to `Done` in the archive commit.
