# Design

## Context

The application currently has no LLM package, production SDK dependency, run model, or AI endpoint. Its synchronous service and repository layers are already established. The [MVP 0.2 plan](../../../docs/MVP_0.2_BACKLOG.md) schedules a provider contract before an adapter, and [ADR 0001](../../../docs/adr/0001-llm-provider-polza-openai-sdk.md) chooses the polza.ai gateway for that later adapter. The published Research API and application settings remain unchanged in this change.

## Goals / Non-Goals

**Goals:** Define a small importable Python boundary for one synchronous text-generation call. Make absent usage and model metadata explicit. Give later services a deterministic fake for offline tests.

**Non-Goals:** SDK integration, credential/configuration handling, HTTP status mapping, prompt assembly, run persistence, cost calculation, retries, tool calling, or Movie Research behavior.

## Decisions

1. **One provider-neutral module in the existing layout.** Put request, result, usage, error types, a `Protocol` with `generate(request) -> response`, and the small `FakeLLMProvider` in `app/core/llm.py`. This is a shared technical contract within the existing `core` package, not a new layer or agent framework. Keep provider-specific imports out of the module. An alternative separate `app/llm/` package adds a layer and files before there is an adapter; a test-only fake would be harder for later service tests to import consistently.
2. **Immutable typed values.** Use frozen, slotted dataclasses for request, result, and optional usage. A request carries `system_prompt`, `user_prompt`, `model`, `max_output_tokens`, and `temperature: float | None`. Reject a non-positive output limit at construction. The result carries `content`, `provider`, `actual_model: str | None`, `usage: LLMUsage | None`, `duration_ms`, and `finish_reason: str | None`; individual usage counts can also be unknown. The first adapter measures elapsed duration even when the upstream response does not report it. Plain Python types avoid a dependency on the SDK and fit the current synchronous architecture. Pydantic wire schemas are unnecessary because this boundary is not an HTTP API.
3. **Stable failures without upstream detail.** Use a small enum of `authentication`, `rate_limited`, `timeout`, `invalid_request`, `invalid_response`, and `unavailable`, wrapped by one exception type with a fixed safe message. The later adapter maps SDK exceptions into these categories and keeps raw response bodies and credentials out of the exception string. HTTP status mapping remains for `feature-016`.
4. **Configurable deterministic fake.** The fake accepts either a response or one normalized failure and records received requests. It does no network I/O and performs no implicit provider/model selection. Contract tests exercise both outcomes, request validation, partial/missing metadata, and the same call shape expected of the later adapter. No live provider is required in CI.

## Risks / Trade-offs

- **Text-only contract may need extension for CAP-001 tool calling** → Keep this change limited to MVP 0.2 generation; require a later spec delta for tool requests and results instead of adding untested generic fields now.
- **A fake in `app/core` ships with runtime code** → Keep it tiny, free of credentials and side effects; it provides a stable dependency for later service tests and local composition.
- **Provider-specific failures may be richer than these categories** → Preserve safe stable categories for callers; `feature-011` can record sanitized diagnostic context separately without changing this boundary.
- **Token usage may be incomplete** → Use `None` for each unknown value; never infer zero or cost from missing fields.

## Migration Plan

No schema or deployment migration is needed. The contract is initially unused by the running application, so deploying it changes no endpoint. Rollback removes the new module and its tests; later changes must not depend on it until this change is accepted.
