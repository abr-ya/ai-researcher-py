# Proposal

## Why

Movie Research Q&A is live, but its `answer` and `sources` response does not show which bounded model and movie-tool operations actually ran or how many tokens the provider reported. CAP-001 M5 needs safe, observable trace and usage before defensible cost accounting and final v0.1 acceptance can proceed.

## What Changes

- Add an execution trace and usage summary to successful `POST /api/v1/movie-research/query` responses without changing the existing `answer` and `sources` fields.
- Record ordered, sanitized model and tool events, elapsed time, call counts, and provider-reported input/output token counts. Distinguish an observed zero from an unknown token count.
- Preserve the observations made before a failed execution in bounded, safe server-side diagnostics while retaining the existing HTTP 503 error envelope.
- Publish the additive response fields in OpenAPI and `docs/api-contract.md`, and cover success, direct answer, omitted usage, multiple rounds, failure, authorization and regression cases with deterministic tests.

No breaking change is intended. Cost calculation (MOV-013), persistent trace storage, a new trace endpoint, frontend work, new database schema, retries, and changes to execution budgets or existing error bodies are out of scope.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `movie-tool-execution`: The bounded execution result gains safe ordered observations and usage aggregation, including partial observations on failure.
- `movie-research-api`: Successful Q&A responses gain additive `trace` and `usage` fields while authorization and the existing failure contract remain intact.

## Impact

Affected layers: `research` (execution accounting), `api` (Q&A response schemas and mapping), and `docs` (published API contract). The existing provider-neutral LLM result supplies per-generation duration and optional token counts; its contract and the provider adapter do not need to change. Tests remain offline and use the existing fake LLM provider and mocked movie-data transport. No `db`, `auth`, `deploy`, or `ci` behavior changes are planned.
