# Design

## Context

See `proposal.md` — Why. There is no LLM code in the repository today (MVP 0.1 is
API + persistence only), so the experiments run entirely outside `app/`: throwaway
scripts under `experiments/llm/` against the live polza.ai gateway. The decision of
2026-12-14 fixed DeepSeek as the model family and the OpenAI SDK as the client; the endpoint
is the polza.ai gateway, which exposes `deepseek/deepseek-v4.1-flash-1214` and speaks the OpenAI protocol.
Direct DeepSeek remains the fallback — only `LLM_BASE_URL` and the model identifier change —
so the design is about how to qualify the path cheaply and reproducibly.

## Goals / Non-Goals

**Goals:**

- Observe, on the record, everything `feature-010`/`feature-011` need from the path:
  system/user message handling, JSON mode support, usage reporting, timeout and error
  behavior, Russian/English quality.
- Record the model's public price and a per-call cost estimate, feeding
  `feature-013`/`feature-017`.
- Close the provider/SDK/model decision in one ADR.

**Non-Goals:**

- Designing the production provider contract (`feature-010` does that; this change only
  supplies observations).
- Any comparison against LiteLLM, Ollama, OpenRouter or other models.
- Load, concurrency or streaming behavior.

## Decisions

- **Dependency handling: `uv run --with openai`, never `pyproject.toml`.** The scripts run
  as `uv run --with openai python experiments/llm/<script>.py`, so the experiment dependency
  never enters the production lockfile. Alternative — a dev dependency group — rejected:
  it mutates `pyproject.toml`/`uv.lock` for throwaway code.
- **Secrets: environment only.** The scripts read `LLM_API_KEY` from the environment
  (the user sets it before the run); nothing is read from or written to a committed file,
  and the key is never printed or logged. The committed `.env.example` carries the variable
  name with an empty value only, and the name is deliberately provider-neutral so the
  credential survives a change of provider or model. This mirrors the production rule
  (secrets arrive through the environment).
- **Qualification matrix, one script per concern, all against `deepseek/deepseek-v4.1-flash-1214`:**
  1. `chat.py` — system+user messages, one English and one Russian research-style task plus
     one small arithmetic task; prints latency, finish reason and usage.
  2. `json_mode.py` — a JSON-shaped answer via `response_format={"type": "json_object"}`
     (or the closest supported mechanism) and validation of the returned JSON.
  3. `errors.py` — deliberately bad key (401-equivalent), nonexistent model name, and a
     very short `timeout` to observe the exception types the adapter must normalize.
     A real 429 is **not** provoked: if one occurs naturally it is recorded, but quota
     abuse is not an experiment goal.
- **Model comparison on identical tasks.** The chat and JSON runs are repeated on three
  alternatives — `deepseek/deepseek-chat`, `qwen/qwen3.8-flash` and `openai/gpt-6-luna` — with
  the same prompts and bounds, so latency, token usage and cost are comparable. The primary
  model is the DeepSeek flash snapshot; `gpt-6-luna` is recorded as the cheap option for
  long-form work, and Qwen as tested but not chosen for this role.
- **Budget bounding:** every call sets `max_tokens` (≤ 1000) and the tasks are short; the
  expected total spend is well under $0.50 against the $5 cap. Usage of every call is
  recorded in the report, so the spend is reconstructible from the report itself.
- **Deliverables:** `docs/research/llm-provider-evaluation.md` holds the per-task records
  (settings, tokens, latency, observed errors, excerpted output quality); the ADR lives at
  `docs/adr/0001-llm-provider-polza-openai-sdk.md` — a new, durable `docs/adr/`
  directory, since the stage plan already anticipates further ADRs (e.g., the worker
  pull-forward decision in `ops-004`).
- **Scripts are committed and Ruff-clean.** They are small, secret-free and document how
  every observation was made, so the qualification is reproducible. They stay in
  `experiments/llm/`, outside `app/`, and must not break `uv run ruff check .`.

## Risks / Trade-offs

- [The API or price changes between the experiment and `feature-011`] → The report and
  the ADR carry the date; the adapter change re-verifies price and error mapping before
  the production release.
- [The experiment spends more than expected] → Hard `max_tokens` bounds, a fixed task
  count, usage recorded per call; the run stops if the $5 cap is hit.
- [The gateway's JSON mode differs from OpenAI's] → That is exactly an observation to record;
  if JSON mode is unsupported, the report says so and `feature-010` plans the fallback.
- [Answers look authoritative but are unverified] → The report states explicitly that the
  outputs are unverified model text without sources, and are excerpted, not published as
  research.

## Migration Plan

Not applicable — no production code, schema or deployment changes. Rollback is deleting
the experiment scripts.

## Open Questions

None. The unknowns (actual JSON-mode support, error shapes, Russian quality) are the
subject of the experiments themselves, not deferrable design unknowns.
