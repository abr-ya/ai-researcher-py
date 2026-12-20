# Design

## Context

See proposal.md and ADR 0002. The current `app/core/llm.py` exposes immutable, SDK-free text request/result types, a synchronous protocol, safe failures, and a one-outcome fake. `app/core/llm_polza.py` sends system/user chat messages through the OpenAI SDK, returns the first usable text choice, sets a finite timeout, and disables retries. No service or route calls this adapter yet. The accepted movie integration decision requires an additive tool-capable provider boundary before CAP-001 starts.

## Goals / Non-Goals

**Goals:** Represent one or more model-selected calls and their correlated server results as plain data; support a subsequent generation round through the same provider; keep existing text callers and tests unchanged.

**Non-Goals:** Execute or authorize tools, parse model arguments into product inputs, provide a generic registry, run a conversation loop, determine movie schemas, or add public endpoints. A live model tool-call probe belongs to the bounded CAP-001 validation stage.

## Decisions

1. **Small typed additions to the existing contract.** Keep `LLMRequest`'s current positional fields and add optional `tools=()` and `continuation=()` at the end. Use immutable, slotted values for a tool definition (name, description, JSON-compatible parameter schema), a selected call (call ID, name, raw argument string), an assistant call message (optional text plus selected calls), and a server tool-result message (call ID plus content). Add `tool_calls=()` to `LLMResult`; keep `content` as a string, using `""` for a valid tool-only result. A new generic message framework would expand the boundary beyond the one CAP-001 use case.

2. **Preserve order and correlation.** The adapter prepends the existing system/user messages, then serializes continuation entries in order: an assistant message with all selected calls, followed by one tool-result message for each call. Contract validation rejects duplicate or blank tool names, blank call IDs, orphan or duplicate results, and unresolved calls before network I/O; product code can represent a tool failure as a tool-result message. The request keeps the caller's model and output limit. The adapter does not invent a tool result or choose a tool.

3. **Treat model arguments as opaque untrusted data.** A selected call's arguments remain a raw string even when that string is invalid JSON. A response missing a string argument payload, nonblank call ID, or nonblank name is invalid_response. The product service must parse and validate arguments against its allowlist and schemas before any TMDB call. Tool schemas are JSON-compatible object schemas, checked for serializability at request construction; the adapter never imports TMDB models or executes functions.

4. **Select a response choice once.** Keep the existing first-usable-choice policy: usable text, valid tool calls, or both. A choice with malformed tool-call fields is rejected as invalid_response rather than silently skipped. A choice with neither text nor calls is skipped; if no usable choice remains, raise invalid_response. Preserve actual model, finish reason, duration and nullable usage, including when content is empty. Continue to map SDK exceptions to the existing categories with no raw body or secret; the client still makes one timed attempt.

5. **Script the fake without breaking its existing constructor.** Add a mutually exclusive sequence of typed results or safe failure categories; the fake records each request and consumes one outcome per call. Exhaustion raises a fixed safe unavailable failure. The original single result/failure configuration keeps its current repeatable behavior. This lets CAP-001 test several model rounds offline without a second fake implementation.

6. **Test through the installed SDK.** Extend `tests/test_llm_contract.py` for type validation and fake sequencing, and `tests/test_llm_adapter.py` with the existing `httpx2.MockTransport` seam. Cover text-only regression, one and several tool calls, mixed content, tool-only content, continuation wire order and IDs, malformed fields, raw invalid-JSON arguments, unchanged usage/failure handling, and one upstream attempt. Run Ruff and the full isolated PostgreSQL suite. No live gateway call is required for this internal contract change; CAP-001 owns the deliberate, budgeted live proof.

## Risks / Trade-offs

- **Tool-call payloads may contain hostile or malformed data** → Preserve raw arguments and require product-side allowlist/schema validation before execution; never log raw payloads or secrets.
- **A tool-only response conflicts with the old text assumption** → Permit empty text only alongside valid calls and retain all text-only behavior by default.
- **A provider may not honor tool declarations** → Offline tests prove serialization and normalization, while CAP-001's live gate proves actual model selection before release.
- **An incomplete continuation may provoke a provider error** → Reject unmatched calls/results locally and test the exact message sequence.

## Migration Plan

No schema or public API migration. The additive request/result fields default to empty tuples; the text-only adapter path and fake constructor remain valid. Ship the internal extension with no route using it, then let the later CAP-001 change own public behavior. Reverting this change affects no stored data or existing endpoint.
