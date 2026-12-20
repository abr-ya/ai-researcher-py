# Design

## Context

See `proposal.md` and `specs/movie-tool-execution/spec.md`. The provider-neutral LLM contract already carries tool definitions, selected calls, and correlated continuation; the Polza adapter and scripted fake implement it. `MovieDataService.search_movies` already validates its own inputs and performs one bounded TMDB request. The public `POST /api/v1/movie-research` is a title-search contract and must remain unchanged.

## Goals / Non-Goals

**Goals:** Make one model-selected search round trip executable and testable without trusting the model's tool name or raw arguments. Return the final model text alongside the actual search candidates for later grounding work.

**Non-Goals:** A user-facing answer, a generic tool registry, repeated tool rounds, or a claim that the final model text is grounded.

## Decisions

1. **Keep orchestration in the research service layer.** Add one `app/services/movie_tool_execution.py` module depending on `LLMProvider` and `MovieDataService`. It owns the fixed tool definition, a strict argument model, one-call control flow, result serialization, and execution-specific safe errors. The API route remains untouched. A generic agent framework or registry adds no value for one allowed tool.
2. **Parse model output as untrusted input.** Require exactly one `search_movies` call, JSON object arguments no larger than 4096 bytes, exactly `title` and optional `year`, trimmed title length 1–255, and strict integer year 1000–9999. Reject unknown properties and multiple calls before TMDB I/O. Use a fixed system instruction and the server's model setting; never let the question set the model or tools.
3. **Preserve call correlation.** If the first result is direct text, return it with an empty candidate tuple. If it contains a call, execute search once, then send `LLMAssistantToolCalls` followed by `LLMToolResult` with the original call ID. Serialize only normalized candidate IDs, bounded title snippets, and release dates into compact JSON; keep the full normalized candidates in the internal result. Require text with no selected calls from the second generation.
4. **Use existing safe failure types.** Propagate categorized `LLMProviderError` and `MovieDataError` without wrapping raw upstream detail. Add a small execution error type with fixed `invalid_question`, `invalid_tool_call`, and `limit_reached` categories. No raw arguments or full prompts go to exception messages or logs.
5. **Cap the paid and network work.** Per invocation allow two model generations, each with at most 500 output tokens, and one TMDB search. A construction helper clamps the real provider timeout to 10 seconds and the movie-data timeout to 5 seconds; the sum of network deadlines is at most 25 seconds. The helper owns and closes both clients. Test callers can inject the scripted fake and a mocked Movie Data service. The later public question endpoint must add its own wall-clock/cancellation policy before exposing this loop to clients.

## Risks / Trade-offs

- [The model may return unsupported or hostile arguments] → Validate the name, raw size, JSON shape, and exact fields before invoking TMDB; tests assert zero network calls on rejection.
- [The final model text can contain invented facts] → Keep it internal and return actual candidates separately; grounded public response is a later spec change.
- [Two model calls can incur cost even without a tool result] → Limit generations and output tokens; no retries; live paid validation remains a separately budgeted gate.
- [Client timeouts do not create a hard end-to-end deadline] → Keep the service internal and require the public endpoint's later design to enforce an overall request budget.

## Migration Plan

No database or HTTP contract migration. The module has no production caller, so release of this slice does not enable paid requests. Reverting it has no stored-data effect.
