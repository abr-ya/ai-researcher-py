# Design

## Context

See [proposal.md](proposal.md) for the M5 motivation. `MovieToolExecutionService.execute` already owns the bounded model/tool loop and returns text plus sources. `LLMResult` supplies per-generation duration and optional token counts; the Polza adapter has retries disabled. The Q&A route maps safe execution, LLM and movie-data failures to the fixed HTTP 503 envelope. No trace store, request table, or general observability framework exists.

## Goals / Non-Goals

**Goals:** Keep one request's trace and usage consistent with the operations the loop actually starts; make the successful response additive and bounded; retain safe partial diagnostics on failure.

**Non-Goals:** Persist traces, expose a failure trace publicly, change provider contracts, infer tokens the provider omitted, compute cost, add retries, or introduce shared tracing infrastructure.

## Decisions

### Collect observations inside the Movie execution loop

Use a request-local collector owned by one `execute` call. Record the request start, then increment a model-attempt counter immediately before each provider call. Measure that call with a monotonic clock and record its event on success or failure. Validate a selected tool first; increment the tool-attempt counter and time the movie-data call only when an approved call is about to start. Record completion after usable final text, or a fixed failure outcome before propagating the existing safe exception. Existing four-generation/three-tool budgets bound the event list to at most nine normal events. This keeps accounting near the actual calls and avoids cross-request mutable state. An API middleware or provider-level global instrumentation would not know which movie-tool validation and budget checks passed.

### Keep the public trace deliberately small

The successful response's `trace` array contains a request event, one event per started generation and approved tool call, and a completion event. `sequence` is the event's stable one-based identifier within that response; it does not expose a provider-supplied call ID. The `kind`, `outcome`, nullable `duration_ms`, and nullable approved `tool_name` are the entire public event shape. Request start has `duration_ms: null`; completed operations and completion have nonnegative measured durations. Internal failure events use the same safe vocabulary plus `failure`/`failed` and are never serialized to the error response. Public trace excludes content and parameters, including movie titles and IDs. A verbose prompt/response log or raw model trace would break the existing secret and untrusted-content boundary.

### Separate observed counts from unknown tokens

The `usage` summary counts started external attempts, not only successful responses: one model call starts at the provider boundary and one tool call starts at the validated movie-data boundary. There are no retries in this execution path, so each attempt is counted once. Total duration is measured from accepted request start through final text. Each completed `LLMResult.usage` contributes its reported input and output tokens independently. Treat a malformed or negative count as unknown, including when a scripted fake supplies one; the real adapter already normalizes invalid counts to `None`. For a successful execution, a token total is `null` if any completed generation omitted or invalidated that count; otherwise it is the sum, including a real zero. A failed model call has no reported token usage and is never assigned zero. In failure diagnostics, keep the known subtotal together with an explicit incomplete marker and failure outcome, so a partial amount is never presented as a complete request total.

### Keep failures within the existing API contract

On success, extend `MovieToolExecutionResult` and `MovieQueryResponse` with typed trace and usage values and update the published example and OpenAPI assertions. On failure, emit one bounded structured diagnostic record from the request-local collector using only safe event kinds, outcomes, counts, timing, approved tool names, and known/unknown token state; then re-raise the existing categorized failure. The route continues to answer the fixed 503 envelope. Do not log the question, answer, model arguments, movie facts, upstream text, URLs, credentials, or exception string. Server-side partial diagnostics meet the M5 failure requirement without widening the public error envelope or adding storage.

## Risks / Trade-offs

- [Provider omits token metadata] → Keep the affected total `null`; test input and output omissions independently.
- [Timing varies between runs] → Assert ordering, bounds, and monotonic nonnegative values instead of exact milliseconds.
- [A failed provider call may have been billable] → Count the started attempt, mark token usage unknown, and make no cost claim.
- [Diagnostics accidentally include untrusted data] → Construct records from fixed enums and numeric counters only; test with secret-looking prompts, tool arguments, and upstream errors.
- [Existing clients parse exact successful bodies] → Keep `answer` and `sources` unchanged, document the additive fields, and update response/OpenAPI regression checks before release.

## Migration Plan

No database migration or new runtime dependency is needed. Release the API addition through the existing verified image path after offline tests and contract checks. A rollback to the previous image removes `trace` and `usage` from successful responses; consumers introduced later must treat these fields as unavailable until the M5 release is accepted. M6 owns the later remote acceptance gate.
