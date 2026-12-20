# Proposal

## Why

Platform MVP 0.2 needs a stable, provider-neutral boundary before the first production LLM adapter is added. A typed request/response contract and deterministic fake let later Research execution and provider adapters be built and tested without coupling business logic to the polza.ai gateway or making paid calls in CI.

## What Changes

- Add an internal `generate(request) -> response` provider contract with typed input and output: system and user content, requested model, output limit and optional temperature; generated content, provider and actual model, optional usage, duration and finish reason.
- Define safe, typed provider failures and represent absent provider metadata as unknown rather than as zero or an invented value.
- Add a deterministic `FakeLLMProvider` for offline contract tests and later service tests.
- Add contract tests for the request/response types, fake behavior, missing metadata and normalized failures.

No public endpoint, runtime settings, production adapter, prompt file, database schema, deployment change or paid network call is part of this change. Tool calling and the Movie Research API remain separate later decisions; this contract must not pretend to support them yet.

## Capabilities

### New Capabilities

- `llm-provider`: Internal provider-neutral generation contract, safe result and failure semantics, and an offline fake that conforms to the same interface.

### Modified Capabilities

- None. The published Research API, authorization, error envelope and application settings retain their current requirements.

## Impact

- **Layer: research.** Add provider-neutral types and protocol within the existing `app/` package layout, plus a test fake and contract tests. No new architectural layer is introduced.
- **API and database:** no observable change; the service still exposes only its existing MVP 0.1 endpoints.
- **Dependencies and deployment:** no OpenAI SDK or provider credential is required by this contract. The first real adapter and its configuration belong to `feature-011` under [ADR 0001](../../../docs/adr/0001-llm-provider-polza-openai-sdk.md).
- **Later work:** `feature-012` assembles Research prompts; `feature-013` onward persists and exposes runs. CAP-001 may need a tool-capable extension, but no tool-loop behavior is introduced here.
