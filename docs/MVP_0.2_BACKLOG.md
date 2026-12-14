# AI Researcher — MVP 0.2: First AI

Status: proposed | Repository: ai-researcher-py | Baseline: the v0.1.0 completion
report, 2026-12-13 ([mvp-0.1-report-2026-12-13.md](mvp-0.1-report-2026-12-13.md),
especially §8–9)

This document is the **stage plan** for MVP 0.2. It decomposes the stage into candidate
changes; it is not an OpenSpec artifact and is not read by the CLI. The individual rows
enter [../openspec/backlog.md](../openspec/backlog.md) one at a time, as each change is
promoted — until then that backlog remains the planning index and `openspec list` remains
authoritative for active work. The stage boundaries themselves follow
[ROADMAP.md](ROADMAP.md) §3 (MVP 0.2).

## Goal and boundaries

A working HTTPS API calls an LLM, persists the history of runs and their results in Neon,
and keeps the costs under control. API 0.1 compatibility is preserved. No web search, no
RAG, no LangGraph, no Redis, no worker. The model's output is not verified research. Every
decision below is provisional; cross-check the IDs against the current OpenSpec backlog.

## Provider integration options

| Option | Implementation | Advantages | Limitations |
|---|---|---|---|
| A | Direct DeepSeek API via httpx or the OpenAI SDK | Fewest intermediaries, a close look at the HTTP layer | Lock-in to one provider |
| B | OpenRouter via the OpenAI SDK | One API, a choice of models | An intermediary; models differ in capability |
| C | LiteLLM SDK | Unifies several APIs | Extra dependencies and complexity |
| D | Ollama on a local PC | Experiments without paying for cloud tokens | Performance; the PC must be available; never run it on the 1 GB VPS |

A/B are the recommended production candidates. C — only if unification is genuinely
needed. D — a separate local experiment. SDK and provider are independent decisions. A
coder-plan subscription is not permission to use the programmatic API. Check the official
terms, prices, limits and data handling before committing. Never publish keys. Pick one
adapter after the experiments; do not implement all of them at once.

Settled at planning (2026-12-14): qualify **option A** first — the DeepSeek direct API
via the OpenAI SDK, primary model `deepseek-chat`; options B–D stay deferred until a real
need.

## Backlog

P0 — required; P1 — desirable; P2 — optional. Every change: proposal, design when needed,
delta specs, tasks, implementation, tests, review, archive.

### 0.2.1 — Preparation

- **research-002 — LLM Provider Evaluation (P0).** Qualify the single chosen path — the
  DeepSeek direct API via the OpenAI SDK, primary model `deepseek-chat` — with small
  scripts under `experiments/llm`: system/user messages, JSON mode, usage extraction,
  timeouts, error behavior, limits, Russian/English tasks. Record the model's price from
  the public price list (no experiment spend). Deliverable:
  `docs/research/llm-provider-evaluation.md` and an ADR fixing the provider, the SDK and
  the primary model. httpx-direct, LiteLLM and Ollama are recorded as considered and
  deferred, not tested. Do not add experimental dependencies to production without a
  reason.
- **research-003 — Model Quality & Cost Comparison (P2, deferred).** Identical tasks on
  several models: the history of Prague, a research plan for Rome, a FastAPI/NestJS
  comparison, analysis of a given text, JSON, Russian/English. Record the model,
  settings, tokens, latency, price, quality, errors. Deferred: run it only if
  `research-002` shows the qualified model to be inadequate in quality or cost, or before
  a deliberate model switch. The experiment budget remains **$5 total**, fixed before
  the first call; the experiment stops when it is exhausted, and the narrowed
  `research-002` is expected to spend only a fraction of it. Never treat the actual
  answers as verified research without sources.
- **debt-001 — Bounded Database Calls (P0).** Connect/pool/statement timeouts, handling of
  Neon unavailability, tests. Verify connection recovery.
- **ops-003 — Environment Separation (P0).** Separate Neon databases for development and
  production, an isolated test PostgreSQL. Separate secrets; migrations go to development
  first. Check the provider firewall and SSH before opening the AI API; do not close the
  existing `debt-003` without verification.

### 0.2.2 — Integration

- **feature-010 — LLM Provider Contract (P0).** A `generate(request) -> response` protocol,
  a typed request/response, a `FakeLLMProvider`. Request: system/user prompt, model, max
  output tokens, optional temperature. Response: content, provider, actual model, optional
  usage, duration, finish reason. Normalized errors; missing metadata is `null`. Contract
  tests.
- **feature-011 — First Adapter (P0).** One adapter per the ADR. Configuration:
  `LLM_ENABLED`, `LLM_PROVIDER`, `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`,
  `LLM_TIMEOUT_SECONDS`, `LLM_MAX_OUTPUT_TOKENS`, `LLM_TEMPERATURE`. Validation, secret
  masking, bounded retries, correct client shutdown. With AI disabled, the research CRUD
  keeps working. Tests with mocked HTTP.
- **feature-012 — Prompt Management (P0).** A versioned
  `app/prompts/research/v1/system.txt`; message assembly; a snapshot of the task and the
  prompt version. State explicitly that no external verification happened. Message-assembly
  tests.

Checkpoint alpha.1: a manual model call from a CLI/script; the paid public endpoint stays
closed.

### 0.2.3 — Execution and persistence

- **feature-013 — Research Run Persistence (P0).** An Alembic migration, repository,
  schemas. Table `research_runs`: UUID `id`, `research_id` FK, status
  `running`/`completed`/`failed`, `provider`, `model`, `prompt_version`, `task_snapshot`,
  `result_text`, nullable `input`/`output`/`total_tokens`, nullable `estimated_cost_usd`
  (Decimal), `duration_ms`, `error_code`, `started_at`/`finished_at` UTC. Indexes on
  `research_id` and time. **Paid history is never destroyed.** The FK stays plain (no
  cascade, no `SET NULL`): `DELETE /research/{id}` answers the same `204` as in 0.1, but
  when the research has runs it is archived instead of removed — `research.archived_at`
  (nullable TIMESTAMPTZ, one more column in this migration) — and `GET`/the list hide
  archived rows, so the observable 0.1 contract does not change. A research without runs
  is hard-deleted as before. Runs keep their `research_id`, so cost history stays linked
  to the task that produced it; the archive interface itself is deferred to the MVP 0.5
  Research Library. The research status stays `created`; the run status is separate.
  Migration and repository tests.
- **feature-014 — Research Execution Service (P0).** Read the task, atomically register
  the run, commit and release the connection, call the LLM, then in a new transaction
  persist the result or the error. Never hold a DB transaction during the network call.
  Protection against concurrent runs (DB constraint/lock), a policy for `running` rows
  orphaned by a restart. The DELETE-during-a-run race needs no extra guard: the research
  is archived (it has a run), and the run completes and persists with its context intact.
  **No idempotency key in 0.2**: a repeat `POST /run` while a run is in flight answers
  `409`; a repeat after the response was lost is explicitly documented as a new paid run,
  bounded by the quotas; the key itself is deferred until the MVP 0.4 worker. Race and
  failure tests.
- **feature-015 — Run API (P0).** `POST /api/v1/research/{id}/run` → `201` with the
  persisted run on success; `GET /api/v1/research/{id}/runs` (paginated);
  `GET /api/v1/research/{id}/runs/{run_id}`. `X-API-Key`; a run is verified to belong to
  the research; the stable error envelope. The model is chosen by the server. Do not open
  the production endpoint before feature-017. Synchronous HTTP, no queue; no idempotency
  key — a retry after a lost response is a new paid run, and `409` covers an in-flight
  duplicate; document the behavior when the client disconnects.

### 0.2.4 — Reliability and cost

- **feature-016 — LLM Error Handling (P0).** `404` research missing, `409` already
  running, `429` local quota exceeded, `502` invalid upstream response, `503`
  unavailable/disabled, `504` timeout. Persist the failed run with a safe `error_code`.
  Never leak the upstream body or a secret. Bounded retries; no indefinite automatic
  retries of a paid call.
- **feature-017 — Usage & Cost Control (P0).** Atomic limits in PostgreSQL, no Redis.
  The values are agreed at planning (2026-12-14): **1 concurrent, 3/min, 30/day,
  10000 chars of task, 2000 output tokens, $0.50/day, $5/month**; refine only in the
  proposal. Reserve an upper cost estimate before the call, account for unfinished
  requests and unknown usage, never treat an unknown cost as zero. A provider-side limit
  where available; a local estimate does not guarantee an exact bill. Test concurrent
  requests and UTC boundaries. Do not open the AI API before this is ready.
- **feature-018 — Result Format (P1).** The run result is **Markdown/text only** in 0.2:
  the model's output is stored and returned as-is in `result_text`. State explicitly that
  it is unverified output without sources; never generate fabricated citations. Structured
  JSON (`title`/`summary`/`sections`/`key_findings`/`limitations`, Pydantic validation,
  prompt-based or native JSON Schema) moves to **MVP 0.3**, where real sources arrive
  anyway; a structure error there must not lead to endless paid retries.
- **feature-019 — Observability (P1, minimal logs P0).** Structured logs: `run_id`,
  `research_id`, `model`, `provider`, `duration`, `usage`, `cost`, `status`, `error_code`.
  Never log prompts, responses or secrets. Check error redaction and log size.

Checkpoint beta: the local API executes and persists runs; limits and errors verified.

### 0.2.5 — Testing and release

- **feature-020 — AI Integration Tests (P0).** An offline fake provider, mocked HTTP; a
  real PostgreSQL with migrations. Success/failure, missing usage, an invalid upstream
  payload, limits, concurrency, restart recovery, no DB transaction held during the LLM
  call, API 0.1 regression. CI never calls a paid API. A manual live smoke only
  deliberately and with a budget.
- **ops-004 — AI Deployment Config (P0).** Secrets on the VPS; the end-to-end deadline:
  SDK timeout, Nginx read timeout, client timeout, graceful shutdown, Docker stop grace.
  The synchronous contract is confirmed; the timeout chain is **60/90/100 seconds** for
  LLM/proxy/client — pin the total duration and the retries in the deployment config.
  Check VPS memory and disk. Migration dev→prod, a rollback compatible with the schema,
  `LLM_ENABLED=false` as the emergency off switch. If the duration turns out
  unacceptable in practice, a separate ADR on pulling the worker forward from 0.4 — never
  a silent addition.
- **ops-005 — Release (P0).** CI, a smoke gate, one bounded live call, verification that
  the result, usage and limits persist, HTTPS, no keys in the logs; update the API
  contract, README, ROADMAP, the deployment runbook and the completion report. Archive
  the mandatory changes; tag `v0.2.0`.

## Optional branches (P2)

- A second adapter: only if a second provider is genuinely needed; contract tests on the
  same scenarios.
- Ollama: a local experiment; never expose the model port to the internet; check RAM and
  speed.
- LiteLLM: a separate spike, weigh the dependencies and the overhead; replace the direct
  SDK only if it pays off.
- Streaming, fallback, model routing, automatic retries, LangGraph — deferred. Fallback
  can increase costs.

## Dependency order

`research-002` → `feature-010` → `feature-011` → `feature-012`; in parallel `debt-001`
and `ops-003`; `research-003` is optional and runs only on need. Then `feature-013` →
`feature-014` → `feature-015` → `feature-016/017/018/019` → `feature-020` → `ops-004` →
`ops-005`. The limits and the
minimal logging are mandatory before the public launch. Tests are added within every
change; `feature-020` verifies the end-to-end scenarios.

## Definition of Done

- API 0.1 is not broken; HTTPS and authorization work.
- One real provider behind a replaceable interface; a fake for CI.
- A run persists the result, the model, the prompt version, the status and whatever usage
  the provider reports.
- The run history is available through the API; no long DB transaction is held during an
  LLM call.
- Errors, timeouts, races, orphaned runs and limits are handled.
- Development and production are separated; tests never touch production.
- A live smoke is confirmed, the documentation is updated, the release is reproducible.

## Decisions to settle

Still open: confirmation of the chosen path by `research-002` — the ADR records the
provider, the SDK and the primary model; a broader model/price comparison is deferred
(`research-003`, optional).

Settled during planning (2026-12-14): the narrowed provider research — **one path
qualified, DeepSeek direct via the OpenAI SDK with `deepseek-chat` as the primary
candidate, the multi-model comparison deferred** (`research-003` → optional); the
experiment budget — **$5 total** for `research-002` + `research-003`; the synchronous
`POST /run` contract with the
**60/90/100 s** timeout chain (worker stays in MVP 0.4); run-history preservation —
**archive behind the unchanged `204`** (`feature-013`), with the archive interface
deferred to MVP 0.5; the `feature-017` quota values — **1 concurrent, 3/min,
30/day, 10000 chars, 2000 output tokens, $0.50/day, $5/month**; the retry policy —
**no idempotency key**: `409` for an in-flight duplicate, a lost response retried is a
new paid run, bounded by the quotas; and the response format — **Markdown/text only**,
with structured JSON moved to MVP 0.3 (`feature-018`, ROADMAP updated accordingly).

The proposed IDs, parameters and HTTP status codes are not approved. This backlog is
based on the v0.1.0 completion report — especially its §8–9 — not on an independent audit
of the repository. Current model prices and availability have not been verified.
