# ADR 0001 — LLM provider: polza.ai gateway, OpenAI SDK, DeepSeek Flash

- Status: **Accepted**
- Date: 2026-12-14
- Change: `research-002-llm-provider-evaluation`
- Evidence: [`../research/llm-provider-evaluation.md`](../research/llm-provider-evaluation.md)

## Context

MVP 0.2 needs a language model behind a replaceable interface. The stage requirements
(`docs/MVP_0.2_BACKLOG.md`) ask for an OpenAI-compatible call path, a structured answer, usage
reporting, timeouts and a cost estimate, all reachable from the current environment (a Russian
VPS and a Windows workstation) with an ordinary API key.

Four candidate models were qualified on identical tasks through the chosen gateway: two DeepSeek
models, one Qwen model and one OpenAI model. Every call was recorded with latency, token usage
and the observed errors; the prices come from the provider's public price list.

## Decision

1. **Endpoint:** the polza.ai OpenAI-compatible gateway, `https://polza.ai/api/v1`. It exposes
   DeepSeek, OpenAI, Qwen and other vendors behind one protocol, which keeps the model choice a
   configuration value rather than an integration.
2. **Client:** the official OpenAI Python SDK (`openai`), used with a custom `base_url` and the
   provider key. It is the same client any OpenAI-compatible endpoint accepts, so a future move
   to a direct provider endpoint needs no new client.
3. **Primary model:** `deepseek/deepseek-v4.1-flash-1214`. Fastest of the four on every task
   (1.4–2.5 s), correct in English and Russian, JSON mode verified, input price 2.65× and output
   price 1.78× below `deepseek/deepseek-chat`, 1M-token context.
4. **Configuration:** `LLM_API_KEY` (provider-neutral name), `LLM_BASE_URL` and `LLM_MODEL`.
   The key never enters the repository; the model and the endpoint are settings, not constants in
   the application.
5. **Alternatives kept on the record:**
   - `openai/gpt-6-luna` — the cheap option for long-form work: half the cost per task, concise,
     1M context, but slower and with a smaller maximum answer;
   - `deepseek/deepseek-chat` — the fallback inside the DeepSeek family if the dated snapshot
     disappears;
   - `qwen/qwen3.8-flash` — tested, not chosen for this role: slowest and most expensive per task
     in the sample because of its verbosity.

## Consequences

- **Positive:** one protocol, one client, one key; the model is a configuration value; the
  measured cost per short task is a fraction of a kopeck; Russian output and JSON mode are
  verified rather than assumed.
- **Aggregator dependency:** the gateway sits between the service and the model vendor. Its
  outage is our outage, and its error vocabulary is not OpenAI's — `AuthenticationError` and
  `BadRequestError` arrive with `error.code` values `UNAUTHORIZED` and `BAD_REQUEST`. The MVP 0.2
  adapter must therefore map failures by **exception type** and treat the code as a hint.
- **Snapshot model:** `deepseek/deepseek-v4.1-flash-1214` carries a date. If the provider retires
  it, the fallback is `deepseek/deepseek-chat`, one configuration change.
- **Timeout budget:** short answers take 1.4–2.5 s, but a long research answer will not. The
  production proxy currently reads for 30 s, so `feature-011` must either keep the synchronous
  answer inside that budget or raise the proxy timeout — a decision that belongs to the execution
  feature, not to this one.
- **Prices in roubles:** the public price list is quoted in RUB; the cost features
  (`feature-013`, `feature-017`) must use the currency the provider bills in and record the date
  of the quote.
- **Billing is not the same as token arithmetic:** the experiment's dashboard shows 0,24 ₽ billed
  against 0,18 ₽ estimated from the reported usage (+33 %), and one request more than the recorded
  calls. The reason is unverified (report, §6), so the cost features must reconcile against the
  dashboard rather than trust local arithmetic alone.

## Alternatives considered

| Alternative | Why not chosen |
|---|---|
| Direct DeepSeek endpoint | Viable and cheaper in theory, but the current key and access path are through polza.ai; the swap is `LLM_BASE_URL` plus a model id, so it can be verified later without code |
| Raw `httpx` client | The SDK already speaks the protocol; hand-written transport adds maintenance for no benefit at this stage |
| LiteLLM | A routing layer MVP 0.2 does not need |
| Ollama / self-hosted model | No hardware for a comparable model at this stage |
| OpenRouter | The same role as polza.ai; a second gateway was not part of the question |
| `deepseek/deepseek-chat` as primary | Slower and more expensive per task than the Flash snapshot in the sample |
| `openai/gpt-6-luna` as primary | Cheapest per task, but slower and it is the only model whose list price has a separate long-request tier; kept as the long-form option |
| `qwen/qwen3.8-flash` as primary | Slowest and most expensive per task in the sample; verbosity costs more than the lower price saves |

## Re-verification trigger

Re-run `experiments/llm/` and revisit this ADR **before `feature-011`** starts, and immediately if
any of the following changes: the provider's price list, the availability of the primary model
id, the gateway's error vocabulary, or the timeout budget of the execution feature.

## Re-verification — 2026-12-20 (before `feature-011`)

The gateway was re-checked before the adapter was written. The build host could not open a
direct TCP connection to `polza.ai`; the probes ran through a SOCKS tunnel on the project VPS,
with the development key staying on the host and never entering the VPS.

| Check | Result |
|---|---|
| Primary model | `deepseek/deepseek-v4.1-flash-1214` present in `GET /api/v1/models` — 381 models (was 375); context 1M, max output 944K |
| Published price | **changed**: 2,43 ₽ input / 12,15 ₽ output per 1M tokens on 2026-12-20 (was 12,15 / 48,59 on 2026-12-14); the ratios in the Decision above are historical |
| Gateway error vocabulary | unchanged: bad key → `AuthenticationError` 401 `UNAUTHORIZED`; unknown model → `BadRequestError` 400 `BAD_REQUEST`; tight timeout → `APITimeoutError` |
| Short call | 2,06 s, `actual_model = deepseek/deepseek-v4.1-flash-1214`, `finish_reason = stop`, usage 40 prompt / 18 completion tokens (≈0,0003 ₽) |
| Timeout budget | a short answer takes ~2 s, inside the 30 s adapter deadline; long answers remain the decision of the execution feature (`ops-004`) |

The decision stands: gateway, client and primary model are unchanged; only the price moved,
downwards.
