# Proposal

## Why

MVP 0.2 needs an LLM behind a replaceable interface (`feature-010`/`feature-011`), and
planning settled on a single path to qualify: DeepSeek models through the OpenAI SDK at the
polza.ai OpenAI-compatible gateway (`https://polza.ai/api/v1`), primary model
`deepseek/deepseek-v4.1-flash-1214`. The gateway is what the stage uses for now; the direct DeepSeek
endpoint stays a fallback that changes only `LLM_BASE_URL` and the model identifier. The
mechanics of the path — JSON mode, usage extraction, timeout and error behavior,
Russian/English output — are unverified, and the model's public price is required by the later
cost features (`feature-013`, `feature-017`). The provider/SDK/model ADR must rest on observed
behavior, not on assumptions.

## What Changes

- Small, throwaway experiment scripts under `experiments/llm/` qualify the chosen path
  end to end: system/user messages, JSON mode, usage extraction, timeout behavior,
  upstream error behavior, Russian and English tasks — on `deepseek/deepseek-v4.1-flash-1214` via the
  OpenAI SDK against the polza.ai gateway.
- The same short tasks are run once on three alternative models — `deepseek/deepseek-chat`,
  `qwen/qwen3.8-flash` and `openai/gpt-6-luna` — so the primary-model choice rests on measured
  latency, token usage and price rather than on a vendor description.
- The model's price is recorded from the public polza.ai price list (no experiment
  spend; the experiment budget cap stays **$5 total** and the spend is expected to be a
  small fraction of it).
- Deliverables: `docs/research/llm-provider-evaluation.md` (observations, per-task
  records) and an ADR fixing the provider, the SDK and the primary model for MVP 0.2.
- httpx-direct, LiteLLM and Ollama are recorded in the report as considered and
  deferred, not tested.

No production code, dependency or API contract changes. The experiment scripts are not a
production dependency: the `openai` package is used via `uv run --with`, never added to
`pyproject.toml`.

## Capabilities

### New Capabilities

- None. This is a research spike: it observes an external service and records findings.
  No system behavior of the AI Researcher service changes, so no spec delta is created
  (`skip_specs: true`).

### Modified Capabilities

- None. Existing specs (all MVP 0.1 capabilities) are untouched.

## Impact

- **Layer: docs** (plus throwaway scripts under `experiments/`, which is not application
  code and carries no production dependency).
- Affected artifacts: new `experiments/llm/` scripts, new
  `docs/research/llm-provider-evaluation.md`, new ADR under `docs/adr/`.
- Unaffected: `app/`, `migrations/`, `tests/`, `pyproject.toml`, `uv.lock`, the API
  contract, CI, the deployment.
- Requires a working polza.ai API key supplied through the environment
  (`LLM_API_KEY` in a git-ignored `.env`); the key never enters the repository,
  the report or the logs.

## Out of Scope

- Any production integration: the provider contract, the adapter, the prompt management
  (`feature-010`/`011`/`012`).
- Multi-model and price comparison (`research-003`, deferred/optional).
- Testing LiteLLM, Ollama or OpenRouter (options B–D; recorded as deferred).
- Streaming, fallback, model routing, retries beyond observation (per the stage plan).
- Any change to the public API, the database or the deployment.
