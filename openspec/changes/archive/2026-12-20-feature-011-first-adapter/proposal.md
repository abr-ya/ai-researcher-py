# Proposal

## Why

`feature-010` established a provider-neutral, text-only generation contract, but the application has no production implementation of it. Platform MVP 0.2 needs one bounded, configurable adapter before prompt assembly and Research execution can call a real model.

## What Changes

- Add one synchronous OpenAI SDK adapter for the polza.ai OpenAI-compatible gateway selected by ADR 0001. It translates a generation request and response without exposing SDK types to callers.
- Add environment-backed LLM settings, an explicit disabled state, validation, and masked provider credentials. Keep Research CRUD and health usable when LLM calls are disabled.
- Normalize SDK and malformed-response failures into the existing safe provider error categories, enforce a call deadline, prevent implicit paid retries, and close the client correctly.
- Add offline adapter and configuration tests using mocked transport; record a deliberate, budgeted live verification gate separately.

Out of scope: a public AI endpoint, Research prompts or runs, database changes, cost enforcement, model tool calling, Movie Research behavior, provider fallback, and deployment timeout changes. This change does not alter the published API.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `llm-provider`: Require a real adapter that conforms to the existing generation contract and safely handles the selected gateway's responses and failures.
- `application-configuration`: Add declared LLM settings, their defaults and validation, an off switch, and masking of the provider credential.

## Impact

- **Layer: research.** Add a provider-specific adapter adjacent to the existing contract in `app/core/llm.py`; keep SDK imports and network I/O out of Research services and API routes.
- **Layer: docs.** Document the LLM settings in `.env.example` and the adapter's local verification path.
- Add the locked `openai` runtime dependency in `pyproject.toml` and `uv.lock` during implementation. No API, database, auth, CI workflow, or production deployment contract changes are proposed.
