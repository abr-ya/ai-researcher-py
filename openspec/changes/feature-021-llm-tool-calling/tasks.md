# Tasks

## 1. Provider-neutral contract and fake

- [x] 1.1 Add immutable tool declaration, selected-call, assistant-continuation, and tool-result types to `app/core/llm.py`; extend `LLMRequest` and `LLMResult` with optional fields while preserving positional text-only construction. Verify with focused contract tests for old constructors, tool-only results, invalid schemas, and malformed or incomplete continuations.
- [x] 1.2 Add ordered scripted outcomes to the offline fake while retaining its repeatable single-outcome behavior. Verify with focused tests for two rounds, request recording, safe scripted failures, and deterministic exhaustion.

## 2. Real provider adapter

- [x] 2.1 Serialize optional tool declarations and ordered continuation messages through the OpenAI SDK without tool execution. Verify with mocked-transport tests that assert wire shape, call IDs, message order, text-only regression, and request validation before network I/O.
- [x] 2.2 Normalize provider choices containing text, tool calls, or both into the neutral result, preserving raw argument strings and metadata. Verify with mocked-transport tests for multiple calls, tool-only responses, mixed responses, malformed fields, invalid JSON arguments, and empty choices.
- [x] 2.3 Preserve the adapter's finite deadline, disabled retries, caller-selected model, and safe failure mapping on tool-capable calls. Verify with mocked-transport tests for timeout/upstream failure, one attempted request, and no raw payload or secret exposure.

## 3. Integration verification

- [x] 3.1 Run `uv run ruff check .` and the full isolated PostgreSQL suite (`TEST_DATABASE_URL` with `docker/compose.test.yml`); verify both commands pass and record the results for review.

## Workflow follow-up

- Archive the change after implementation review and the repository's per-stage commit approvals.
- Set the backlog row to `Done` only after archive, then start the CAP-001 change under the one-active-change rule.

## Verification

| Check | Result |
|---|---|
| contract tests (1.1–1.2) | `uv run pytest tests/test_llm_contract.py -q` — `84 passed`: old positional constructors, tool-only and mixed results, invalid schemas and tool fields, malformed/orphan/duplicate/unresolved continuations, two-round continuation, scripted outcomes, scripted failure, exhaustion |
| adapter tests (2.1–2.3) | `uv run pytest tests/test_llm_adapter.py -q` — `51 passed` through the real SDK and `httpx2.MockTransport`: text-only body unchanged (no `tools`), tool declarations in order, continuation wire order and call IDs, two-round tool trip without execution, tool-only and mixed responses, raw invalid-JSON arguments preserved, malformed call fields → `INVALID_RESPONSE` (a malformed choice is rejected, not skipped), tool-capable 429/503/timeout mapped safely with one attempt and no raw body or key, invalid continuation never reaches the network |
| focused run | `uv run pytest tests/test_llm_contract.py tests/test_llm_adapter.py tests/test_config.py -q` — `171 passed` |
| 3.1 lint | `uv run ruff check .` — `All checks passed!` |
| 3.1 full suite | `uv run pytest -q` with `TEST_DATABASE_URL` against the `postgres:17-alpine` container of `docker/compose.test.yml` — `460 passed in 27.33s` |
| live provider call | not required for this internal contract change; CAP-001 owns the deliberate, budgeted live tool-call proof |
| OpenSpec | `openspec validate feature-021-llm-tool-calling --strict` — valid |
