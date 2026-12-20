# Design

## Context

See [proposal.md](proposal.md) for the motivation. The current `app/core/llm.py` contains a synchronous, SDK-free request/result/error contract and fake; there is no real adapter or `openai` runtime dependency. `app/core/config.py` owns every runtime setting. `.env.example` already names three LLM variables for experiments, but the application does not read them. ADR 0001 selects polza.ai via the OpenAI SDK and requires re-verification before implementation. No route calls an LLM yet.

## Goals / Non-Goals

**Goals:** Make one real text-generation provider available to later services through the existing contract, with safe configuration, finite latency, explicit resource cleanup, and deterministic offline tests.

**Non-Goals:** Attach a provider to `create_app`, expose a paid route, persist runs, add tool calling, calculate cost, or settle the full HTTP execution deadline. `feature-012` owns prompt assembly; `feature-014` onward owns execution; `feature-016` owns the public error mapping and retry policy; `feature-017` owns quotas. Movie Research needs a separate tool-capable contract decision.

## Decisions

1. **Keep the provider boundary and the adapter separate.** Put the adapter in `app/core/llm_polza.py`; keep `app/core/llm.py` free of SDK types. The adapter implements `LLMProvider.generate(LLMRequest) -> LLMResult` and a `close()` method. A small factory takes `Settings`, rejects disabled use before client construction, and returns a configured adapter. Later services own the provider lifecycle and call `close()` in `finally` or use a context manager. No app-wide client is created until an actual caller exists. A generic provider registry or agent package would add machinery with one implementation.

2. **Use one synchronous SDK call.** Add a locked `openai` production dependency. Construct `OpenAI` with the configured HTTPS `base_url`, masked key, finite timeout, and `max_retries=0`. Send system and user messages, request model, output limit and optional temperature through chat completions. Preserve the request's model: `LLM_MODEL` is the server-selected default for future callers, not a silent override. The result carries provider `polza`, monotonic elapsed milliseconds, the first usable choice's text, and only metadata actually present. `usage.prompt_tokens` and `usage.completion_tokens` map to the existing nullable fields. Missing or non-string text and missing choices are invalid responses. No raw response is logged.

3. **Choose safe configuration defaults and fail closed only when enabled.** Add `LLM_ENABLED=false`, `LLM_PROVIDER=polza`, `LLM_BASE_URL=https://polza.ai/api/v1`, `LLM_MODEL=deepseek/deepseek-v4.1-flash-1214`, `LLM_TIMEOUT_SECONDS=30`, `LLM_MAX_OUTPUT_TOKENS=2000`, `LLM_TEMPERATURE` unset, and `LLM_API_KEY` as `SecretStr`. Empty values in `.env.example` for base URL/model mean the documented defaults; normalize them centrally in `Settings`. Validate the enabled configuration before constructing a client; an enabled configuration without a key fails validation. Keep disabled startup and Research CRUD independent of an LLM credential. A disabled provider request raises a safe unavailable failure; no public 503 route exists yet. The timeout is per generation call; `ops-004` later sets the full proxy/client deadline chain.

4. **Map failures by SDK exception type, never error-body text.** Authentication, rate limit, bad request/unprocessable entity, and timeout map to their existing categories. Connection errors and other status/server errors map to unavailable; malformed successful responses map to invalid response. Catch otherwise unexpected SDK/transport failures at the adapter boundary and return a fixed safe category, without chaining provider exceptions into user-visible or routine logs. Gateway error codes may be used for diagnostics only if safe, but do not determine the category. Disable SDK retries because an interrupted generation may already be billable; `feature-016` can introduce a separately justified, bounded policy. A 30-second deadline is finite, though the SDK cannot guarantee the remote service did not complete after a local timeout.

5. **Verify with a mocked HTTP transport.** Tests exercise the actual SDK serialization and response parsing through `httpx.MockTransport` (or an equivalent injected transport), including messages, optional temperature, model, output limit, usage, missing metadata, invalid payload, each error category, timeout, no second request, disabled factory, secret masking, and `close()`. Existing `FakeLLMProvider` contract tests remain. No test connects to polza.ai. A live manual call is a separate, bounded gate with an explicitly configured development credential and budget; never run it in CI or print the key.

## Risks / Trade-offs

- **The dated primary model or gateway behavior may have changed** → Before implementation, re-check model availability, gateway error types, prices and realistic request timeout against ADR 0001. Record findings; if the selected path no longer works, amend the ADR and this change before coding against a different provider.
- **A timeout does not prove a call was free** → Disable automatic retries; later quota accounting treats uncertain usage as unknown, not zero.
- **The 30-second adapter deadline may be too short for long answers** → Use a short manual adapter check only here. Revisit the end-to-end 60/90/100-second plan in `ops-004`, before a paid public route opens.
- **An SDK update may change exception or response shapes** → Lock the dependency and test through the actual SDK with mocked transport; normalize failures at one boundary.

## Migration Plan

There is no schema or public API migration. Add the dependency and settings with LLM disabled by default, then the adapter and offline tests. Rollback removes these changes without affecting stored data or existing endpoints. Production remains disabled until later execution, cost-control, and deployment changes are verified and explicitly released.
