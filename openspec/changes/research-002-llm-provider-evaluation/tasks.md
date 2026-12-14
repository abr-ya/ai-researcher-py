# Tasks

## 1. Experiment scripts

- [ ] 1.1 Create `experiments/llm/chat.py`: system+user messages against `deepseek/deepseek-chat`
  via the OpenAI SDK (`LLM_BASE_URL`, the polza.ai gateway), one English and one Russian
  research-style task plus one small arithmetic task, `max_tokens` ≤ 1000; prints latency,
  finish reason and usage. Verify: with `LLM_API_KEY` set, `uv run --with openai python
  experiments/llm/chat.py` answers all three tasks and prints usage.
- [ ] 1.2 Create `experiments/llm/json_mode.py`: request a JSON-shaped answer with
  `response_format={"type": "json_object"}` (or the closest supported mechanism) and
  parse the result. Verify: the script runs and reports whether the returned text is
  valid JSON, plus the observed usage.
- [ ] 1.3 Create `experiments/llm/errors.py`: a deliberately bad key, a nonexistent model
  name and an artificially short `timeout`; catch and print the exception types only.
  Verify: the script runs, prints the observed exception class per case and never prints
  the real key or an upstream body verbatim.
- [ ] 1.4 Verify the scripts stay out of production: `uv run ruff check .` passes with
  the new files, and `git grep -nE 'sk-[A-Za-z0-9]' -- experiments/ docs/` finds nothing
  (no key literals anywhere in the tree).
- [ ] 1.5 Add `LLM_API_KEY=` to `.env.example`, named after the role rather than a provider
  or a model, and use the same name in the experiment scripts. Verify: the example lists
  the variable with no value, the scripts read that name, and `git grep` finds no secret.

## 2. Qualification run and price record

- [ ] 2.1 Run the full matrix (1.1–1.3) once against the live API and record, per call:
  task, settings, token usage, latency, finish reason, observed errors. Verify: the
  recorded table covers every script and the summed estimated cost stays under the $5
  cap (expected: well under $0.50).
- [ ] 2.2 Record the official `deepseek/deepseek-chat` price (input/output per 1M tokens) from
  the public polza.ai price list, with the source URL and the date. Verify: the price
  and source appear in the report and are dated 2026-12.

## 3. Report and ADR

- [ ] 3.1 Write `docs/research/llm-provider-evaluation.md`: qualification matrix results,
  per-call records, JSON-mode findings, error/timeout observations, price record, the
  explicit statement that all outputs are unverified model text without sources, and the
  deferred options (httpx-direct, LiteLLM, Ollama, OpenRouter) as considered-not-tested.
  Verify: the report renders (headings, tables) and every number traces to a recorded
  call from task 2.1.
- [ ] 3.2 Write `docs/adr/0001-llm-provider-polza-openai-sdk.md`: context, the
  decision — the polza.ai gateway, OpenAI SDK, `deepseek/deepseek-chat` as the primary model for
  MVP 0.2 — consequences and the re-verification trigger (price or API change before
  `feature-011`). Verify: the ADR references the report and names all three decisions
  (provider, SDK, model).
- [ ] 3.3 Final check of the deliverables: `uv run ruff check .` clean,
  `git grep -nE 'sk-[A-Za-z0-9]'` over the whole diff clean, and the two documents exist
  at their documented paths.

## Workflow follow-up

- Archive the change with `openspec archive "research-002-llm-provider-evaluation"`
  (`--skip-specs` is already declared in the change metadata).
- Set the `research-002` backlog row to `Done` in the same commit as the archive.
