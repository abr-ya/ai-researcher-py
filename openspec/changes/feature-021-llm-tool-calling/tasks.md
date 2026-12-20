# Tasks

## 1. Provider-neutral contract and fake

- [ ] 1.1 Add immutable tool declaration, selected-call, assistant-continuation, and tool-result types to `app/core/llm.py`; extend `LLMRequest` and `LLMResult` with optional fields while preserving positional text-only construction. Verify with focused contract tests for old constructors, tool-only results, invalid schemas, and malformed or incomplete continuations.
- [ ] 1.2 Add ordered scripted outcomes to the offline fake while retaining its repeatable single-outcome behavior. Verify with focused tests for two rounds, request recording, safe scripted failures, and deterministic exhaustion.

## 2. Real provider adapter

- [ ] 2.1 Serialize optional tool declarations and ordered continuation messages through the OpenAI SDK without tool execution. Verify with mocked-transport tests that assert wire shape, call IDs, message order, text-only regression, and request validation before network I/O.
- [ ] 2.2 Normalize provider choices containing text, tool calls, or both into the neutral result, preserving raw argument strings and metadata. Verify with mocked-transport tests for multiple calls, tool-only responses, mixed responses, malformed fields, invalid JSON arguments, and empty choices.
- [ ] 2.3 Preserve the adapter's finite deadline, disabled retries, caller-selected model, and safe failure mapping on tool-capable calls. Verify with mocked-transport tests for timeout/upstream failure, one attempted request, and no raw payload or secret exposure.

## 3. Integration verification

- [ ] 3.1 Run `uv run ruff check .` and the full isolated PostgreSQL suite (`TEST_DATABASE_URL` with `docker/compose.test.yml`); verify both commands pass and record the results for review.

## Workflow follow-up

- Archive the change after implementation review and the repository's per-stage commit approvals.
- Set the backlog row to `Done` only after archive, then start the CAP-001 change under the one-active-change rule.
