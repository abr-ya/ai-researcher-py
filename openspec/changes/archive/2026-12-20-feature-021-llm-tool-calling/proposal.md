# Proposal

## Why

ADR 0002 identifies one prerequisite before CAP-001 Movie Research can use model-selected tools: the current LLM contract and polza adapter support text only. Add tool-capable calls at the shared provider boundary now so the product change can focus on its TMDB tools and bounded orchestration without forking that boundary.

## What Changes

- Extend the provider-neutral generation request with optional tool definitions and a typed continuation of prior assistant tool calls and server tool results.
- Extend the result with typed model-selected tool calls while preserving text completions, reported metadata, safe failures, and the existing call shape by default.
- Teach the polza/OpenAI SDK adapter to serialize tools and continuation messages and to normalize tool-call responses, including tool-only responses and malformed payloads.
- Extend the offline fake to script multiple calls and verify the full provider interaction without a paid request.

Out of scope: a tool registry or allowlist, argument execution or trust, TMDB, a tool loop, a movie route, prompts, persistence, cost control, new configuration, and live provider qualification. CAP-001 owns tool validation, execution bounds, grounding, and the public API.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `llm-provider`: Add optional provider-neutral tool declarations, correlated continuation messages, tool-call results, and adapter/fake behavior while keeping existing text-only generation compatible.

## Impact

- **Layer: research.** Extend `app/core/llm.py` and `app/core/llm_polza.py`; keep SDK types inside the adapter. Add focused offline contract and adapter tests.
- **Layer: docs.** Document the internal tool-call contract and the boundary with CAP-001. No published HTTP API, database, auth, deploy, or CI contract changes.
