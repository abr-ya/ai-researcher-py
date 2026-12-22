# Architecture Audit — CAP-001 Movie Research Integration

Change: `research-004-movie-research-architecture-audit` · Layer: docs (inspection only).

**H2 status:** `GO WITH DEPENDENCIES`, accepted by the owner on 2026-12-20 —
[ADR 0002](../adr/0002-movie-research-integration.md).
Test results: ruff **PASS**, pytest **384 PASS**, OpenAPI **PASS** at tested SHA
`083eaf1` (§7).

This report is the evidence base for the H2 decision ADR. Sections are recorded in
dependency order as the audit progresses: PLAT-001–003 and PLAT-004–006 are recorded
(this commit and the baseline commit), then the decision and handoff (ADR and
planning corrections). Every claim below was verified against the checkout at the
recorded SHAs; unverified behavior is marked `UNKNOWN`, never inferred from roadmap
documents.

## 1. Baseline and environment (PLAT-000, task 1.1)

| Item | Value |
|---|---|
| Branch | `research-004-movie-research-architecture-audit` |
| Base SHA | `82ce39387926fe1dc7a4e4cce70740dd06cb7033` (merge of PR #24; `feature-011` merged and archived) |
| Audit head SHA | `7d270ba3edb3b478106a968c135047feea6e7e8f` (proposal commit, documentation only) |
| Recorded on | 2026-12-20T12:02:05Z |
| Worktree status | clean (`git status --short` empty) |
| Tree vs base | `git diff 82ce393 --stat -- app/ tests/ migrations/` → 0 changed files; findings about application code apply verbatim to the base SHA |

Toolchain (commands: `uv run python --version`, `uv --version`, `uv run openspec --version`,
`uv run pytest --version`, `uv run ruff --version`, plus `import` checks for the libraries):

- Python 3.13.18 (uv-managed, per `pyproject.toml`; never the system interpreter)
- uv 0.13.13 · OpenSpec CLI 1.16.0 · pytest 9.2.0 · ruff 0.17.6
- FastAPI 0.166.0 · SQLAlchemy 2.1.10 (synchronous, psycopg 3) · openai SDK 3.74.1

Test tooling: the suite runs only against the disposable PostgreSQL of
`docker/compose.test.yml` (tmpfs, port 5433). `tests/conftest.py` stops the run in
`pytest_configure` when `TEST_DATABASE_URL` is absent and never falls back to
`DATABASE_URL` or `.env`; the schema is built by `alembic upgrade head` through the
production migration path, and the `research` table is truncated around every test.
No paid provider or production database is reachable from this setup.

Source documents inspected: `docs/architecture/architecture-audit-backlog.md` (task
labels PLAT-001…007), `docs/architecture/parallel-development-plan.md`,
`docs/MVP_0.2_BACKLOG.md`, `docs/capabilities/movie-research/cap-001-movie-research-v0.1-backlog.md`,
`docs/adr/0001-llm-provider-polza-openai-sdk.md`, `docs/ROADMAP.md`, `AGENTS.md`,
and the capabilities under `openspec/specs/`.

## 2. As-is architecture map (PLAT-001, task 1.2)

### App factory and mounting

`app/main.py:20` `create_app()`: applies the log level, registers the error handlers
(`app/api/errors.py`, one `{"error": {code, message}}` envelope), mounts the health
router at the root, and mounts the versioned router under `settings.api_v1_prefix`
(`/api/v1`) **with `Depends(require_api_key)` on the whole router** — any resource
mounted into `app/api/v1/router.py` is protected without touching the resource module.

Routes present: `/health`, `/health/ready` (`app/api/v1/health.py`) and the Research
CRUD (`app/api/v1/research.py`): `POST /api/v1/research` (201), `GET /api/v1/research`
(paginated envelope, limit 1–100, `created_at DESC` with `id DESC` tiebreak),
`GET /api/v1/research/{id}`, `DELETE /api/v1/research/{id}` (204).

### Dependencies and configuration

- `require_api_key` — `app/core/security.py:26` (API-key check, fixed rejection text)
- `get_settings` — `app/core/config.py:156` (single settings object; LLM settings
  default to disabled and are validated when enabled)
- `get_session` — `app/core/database.py:76` (one session per request; rollback on
  exception, always closed; the dependency never commits)
- `get_research_service` — `app/api/v1/research.py:26` (service built per request
  on top of its own session/repository)

### The existing Research request path (traced)

`POST /api/v1/research` `{title, task}` → `require_api_key` → `get_research_service`
→ `get_session` → `ResearchService.create` (`app/services/research.py:20`) →
`ResearchRepository.create` (`app/repositories/research.py:22`, owns the commit) →
`ResearchRead` with `201`. The service knows no HTTP and no SQLAlchemy; the repository
owns SQL and the transaction boundary. This is the layering fixed by `AGENTS.md` §3.

### Import direction (verified)

`grep -rn "^from app\." app/` shows: `main` → `api`, `core`; `api` → `core`, `models`,
`repositories`, `schemas`, `services`; `services` → `models`, `repositories`;
`repositories` → `models`; `core` → `core` only. No upward import exists. The
`llm_polza` adapter (`app/core/llm_polza.py`) imports only `app.core.config` and
`app.core.llm` plus the SDK.

### Tests (inventory)

26 test modules under `tests/`, including `test_research_api.py`,
`test_research_service.py`, `test_research_repository.py`, `test_security.py`,
`test_errors.py`, `test_health*.py`, `test_config.py` (LLM settings),
`test_llm_contract.py` (provider-neutral contract, 28 cases) and
`test_llm_adapter.py` (polza adapter, 31 collected cases over a mocked transport). Baseline run
results are recorded in §7 (PLAT-006), not claimed here.

### Candidate extension points

1. A new resource is a new module in `app/api/v1/` plus one `include_router` line in
   `app/api/v1/router.py`; the router-level key dependency covers it automatically.
2. A new provider is an implementation of the `LLMProvider` protocol
   (`app/core/llm.py`); the fake and the polza adapter are the two existing proofs.
3. New configuration is a field of `Settings`; `.env.example` documents it.
4. No new architectural layer is required for a product endpoint; the layering of
   `AGENTS.md` §3 already places route → service → repository.

## 3. LLM and tooling capability matrix (PLAT-002, task 1.3)

Each item is marked against the code at the base SHA, with the evidence path; roadmap
documents were not used as evidence.

| Item | Status | Evidence |
|---|---|---|
| Provider-neutral contract (types, protocol, safe failures, offline fake) | **PRESENT** | `app/core/llm.py`; `tests/test_llm_contract.py` (28 cases); `openspec/specs/llm-provider/spec.md` |
| Real text-generation adapter (polza.ai via OpenAI SDK) | **PRESENT** | `app/core/llm_polza.py` (`PolzaLLMProvider`, `create_llm_provider`); `tests/test_llm_adapter.py` (31 collected cases, mocked `httpx2` transport, no paid call); ADR 0001 |
| Adapter wired into a running endpoint or service | **ABSENT** | no module outside `app/core` imports `llm_polza` or `app.core.llm`; the adapter is callable code, not yet used by any route |
| Tool schemas (typed tool definitions, allowlist) | **ABSENT** | no tool/function definitions anywhere in `app/` (grep `-i tool` over `app/` matches only `functools` imports) |
| Model tool calling (tools/tool_choice in a request) | **ABSENT** | the adapter sends only `model`, `messages`, `max_tokens` and optional `temperature` (`app/core/llm_polza.py:68-77`); `LLMRequest` has no tool fields (feature-010 design excluded them deliberately) |
| Tool execution loop (model-selected tools, bounded iteration) | **ABSENT** | no loop or orchestration code exists; nothing imports a tool registry |
| Request trace (observable events of a run) | **ABSENT** | no trace recording or persistence of LLM call events |
| Usage capture (token counts, unknown-safe) | **PRESENT** | `LLMUsage` normalized per count in `app/core/llm_polza.py:185` (`_usage_or_none`), returned inside `LLMResult` |
| Usage persistence / aggregation / cost | **ABSENT** | usage lives only in the in-memory result; nothing stores it |
| Prompt assembly for Research | **ABSENT** | scheduled as `feature-012` in `docs/MVP_0.2_BACKLOG.md` (cited as roadmap, not evidence of code) |

Conclusion for CAP-001: the platform offers a proven text-only generation boundary and
a proven pattern for adding providers, but **every tool-related capability — schemas,
model-selected calling, execution loop, trace — is ABSENT** and must be designed as a
new, owned extension; it cannot be reused from existing code.

## 4. Data model and migration map (PLAT-003, task 1.4)

- **Models:** one entity, `Research` (`app/models/research.py`), table `research`:
  `id` (UUID, application-generated), `title` (VARCHAR 255, not-blank check),
  `task` (TEXT, not-blank check), `status` (VARCHAR 30, `created` only today),
  `created_at`/`updated_at` (TIMESTAMPTZ, UTC). `app/models/base.py` fixes the
  constraint naming convention for future migrations.
- **Sessions:** per-request session from `get_session` (`app/core/database.py:76`);
  repositories own commits; the engine bounds every transaction
  (`SET LOCAL statement_timeout = 5000`, connect/pool timeouts 10 s — details and
  measurements belong to PLAT-004).
- **Migrations:** single head `20261210_0001` (`down_revision: None`,
  `migrations/versions/20261210_0001_create_research_table.py`). Alembic is the only
  schema path; the container entrypoint never migrates (release-time one-off via
  `ops/deploy.sh`, with a dev-branch proof gate for rollback compatibility).
- **Table ownership:** `research` belongs to the Platform `research-api` /
  `research-persistence` capabilities (`openspec/specs/`).
- **Test database:** disposable PostgreSQL (`docker/compose.test.yml`, tmpfs),
  `TEST_DATABASE_URL` gate, schema built by the same Alembic path, truncation between
  tests (`tests/conftest.py`).

**Is a CAP migration necessary?** **No — for CAP-001 v0.1 as scoped.** The approved
backlog explicitly excludes "a new queue or database solely for this capability" and
defers any persistence to its own design decision
(`docs/capabilities/movie-research/cap-001-movie-research-v0.1-backlog.md`, Proposed exclusions);
the planned endpoint answers synchronously with `request_id`, `sources`, `trace` and
`metrics` in the response body, none of which require a table. The existing `research`
table is the compatibility baseline and must not be altered by the product change.
If a later stage wants saved movie-research history, that is a separate OpenSpec change
with its own migration and rollback-compatible proof — recorded as a residual decision
for the ADR, not a blocker.

## 5. Execution map (PLAT-004, task 2.1)

- **Threading model.** Every route handler is a synchronous `def` (verified by grep
  over `app/api/v1/`: no `async def` handler exists), so Starlette runs each request
  in the anyio worker threadpool — the event loop is never blocked by database or
  LLM I/O. The threadpool capacity is the library default (40 threads per process);
  actual saturation under load is **UNKNOWN** (no load test exists in the repository).
- **Database deadlines.** The spec requirement "Every database operation of a request
  is bounded in time" (`openspec/specs/database-access/spec.md`) is implemented in
  `app/core/database.py:50`: `connect_timeout` 10 s, `pool_timeout` 10 s, and
  `SET LOCAL statement_timeout = 5000` on every transaction begin
  (`app/core/database.py:60`). The unbounded hang that motivated the bounds was
  observed and measured on 2026-12-11 (`GET /api/v1/research` unanswered after 20 s
  while the database was degraded; archived `debt-001`); the bounds are verified
  today by `tests/test_database_bounds.py` within the passing suite of §7.
- **LLM deadlines.** The OpenAI client is built with `timeout=llm_timeout_seconds`
  (default 30 s) and `max_retries=0` (`app/core/llm_polza.py:130-136`): a generation
  is attempted exactly once, because an interrupted request may already be billable.
  Deadline and single-attempt behavior are verified offline against a mocked
  transport in `tests/test_llm_adapter.py`.
- **Cancellation and cleanup.** The per-request session rolls back and closes on any
  exception (`app/core/database.py:76`); the provider closes its client through
  `close()`/context-manager (`app/core/llm_polza.py:102-115`). A client disconnect
  does **not** cancel a synchronous handler thread: a slow LLM call runs to its own
  deadline. Shutdown is bounded instead — uvicorn `--timeout-graceful-shutdown 30`
  (`docker/Dockerfile:54`) and the compose stop grace period of 30 s. Measured
  cancellation latency: **UNKNOWN**.
- **Concurrency controls.** No concurrency limiter or semaphore exists for LLM calls
  (nothing calls the adapter yet). The engine uses SQLAlchemy `QueuePool` defaults
  (pool_size 5, max_overflow 10 — library defaults, not set explicitly); pool
  exhaustion behavior is bounded by `pool_timeout` 10 s. The readiness probe is
  bounded by a 5 s thread join with a daemon worker and cached probe engines
  (`app/core/database.py:93-127`; the caching was measured in archived `debt-002`:
  a fresh engine cost 2.3–2.9 s per check versus 1.3 s for a raw connection,
  recorded 2026-12-15).
- **Worker availability.** One uvicorn process per container
  (`docker/Dockerfile:54` — no `--workers` flag), `restart: on-failure` in compose,
  and a readiness gate before traffic switches during release. No Redis/worker
  exists (MVP 0.4 in the roadmap — cited as plan, not as code).
- **Implication for CAP-001.** A synchronous movie-research request holding one
  threadpool thread across a multi-call LLM + TMDB sequence is a capacity risk that
  is **UNKNOWN** today. The CAP backlog already demands bounded execution; the ADR
  must carry an explicit per-request bound (tool-call and wall-clock) so the answer
  degrades safely instead of starving the pool.

## 6. Security and operating boundaries (PLAT-005, task 2.2)

Inspected against the published specs; each row separates a CAP blocker (work the
product or prerequisite change must own) from general platform debt.

| Boundary | State today (evidence) | For TMDB/LLM integration |
|---|---|---|
| API-key authorization | router-level dependency covers every `/api/v1` route (`app/core/security.py`, spec `api-key-authorization`) | not a blocker — a movie route inherits it by mounting into the versioned router |
| Request validation | Pydantic schemas, stable `422` with field details (spec `error-contract`, `research-api`) | not a blocker — same pattern for the movie request schema |
| Safe errors | one envelope, no internals (spec `error-contract`); LLM failures already reduce to fixed safe text (`llm-provider` spec, `app/core/llm_polza.py`) | design requirement, not a blocker: a TMDB adapter must keep bodies and the token inside the adapter, exactly as the polza one does |
| Configuration | single `Settings`; the `LLM_*` block shows the required pattern — disabled-by-default switch, `SecretStr` credential, https URL validation when enabled, `.env.example` documentation (spec `application-configuration`) | named work in the product change: a `TMDB_*` block follows the same pattern; not invented here |
| Logging | only the root log level is set (`app/main.py:40`); no request/access logging middleware exists (grep over `app/` finds none) | **general debt, not a CAP blocker**: v0.1 returns its trace in the response body and requires no server-side log; persistent logging is a separate platform change if wanted |
| Release secrets | `.env` on the VPS mode `600` owner `deploy`, git-ignored, never in the image (`docs/ci-cd/deployment.md` §3); CI is secret-free (asserted by `tests/test_ci_workflow.py`); the release workflow carries only the `production` Environment-scoped SSH credential (`.github/workflows/release.yml:164-190`) | not a blocker — a TMDB key would live only in `/opt/ai-researcher/.env`, beside `DATABASE_URL`/`API_KEY`/`LLM_API_KEY` |

CAP blockers (absent today, required by the product change): tool schemas with an
allowlist and server-side validation; bounded tool execution; the TMDB transport with
secret-via-settings; grounded sources and an observable trace in the response; the
movie request/response contract. General debt (real, but not CAP-001's to fix):
no request logging; the single-process worker model; background execution deferred
to MVP 0.4; threadpool saturation unmeasured.

## 7. Compatibility baseline (PLAT-006, task 2.3)

Tested SHA `083eaf1` — the worktree is identical to the base `82ce393` for `app/`,
`tests/` and `migrations/` (§1), so the results describe the audited code. The run
used the disposable PostgreSQL of `docker/compose.test.yml` with
`TEST_DATABASE_URL`; no production database, no paid provider and no release action
was touched.

| Check | Command | Result |
|---|---|---|
| Lint | `uv run ruff check .` | **PASS** — all checks passed |
| Test suite | `uv run pytest` | **PASS** — 384 passed in 27 s |
| OpenAPI | `TestClient` `GET /openapi.json` | **PASS** — 6 paths (`/health`, `/health/ready`, 4 × research), `APIKeyHeader` scheme, 7 schemas; no movie path exists |

- The 384 passing tests cover the Research CRUD end to end
  (`test_research_api/integration/repository/service/schemas`), health and readiness
  (`test_health*`), the error contract (`test_errors`), authorization
  (`test_security`), configuration including LLM settings (`test_config`), and the
  offline LLM contract and adapter (`test_llm_contract`, `test_llm_adapter`).
- The release path was reviewed **read-only**: `docs/ci-cd/deployment.md`
  (provisioning, release procedure §8, rollback and limits), `ops/deploy.sh`,
  `ops/smoke-test.sh` (the `--release` gate), `.github/workflows/release.yml`, and
  the completion evidence `docs/reports/automatic-deployment-completion-2026-12-19.md`.
  A production drill was **NOT_RUN** by design.
- **Compatibility conclusion:** the baseline is green. A CAP-001 change must keep
  all 384 tests passing, add its own coverage, and leave the OpenAPI of the existing
  health and research paths byte-compatible (adding a new path is additive and
  safe; changing existing ones is not).

## 8. Capability comparison and dependency order (PLAT-007, task 3.1)

Actual capabilities (§2–§7) against the Platform MVP 0.2 stage plan
(`docs/MVP_0.2_BACKLOG.md`) and the CAP-001 v0.1 scope
(`docs/capabilities/movie-research/cap-001-movie-research-v0.1-backlog.md`):

| Capability | Platform plan | Actual (evidence) | CAP-001 v0.1 need |
|---|---|---|---|
| Provider-neutral contract | `feature-010` — done | **PRESENT** (§3) | needs a **tool-capable extension** (schemas, tool calls in request/result) |
| Text adapter (polza/OpenAI SDK) | `feature-011` — done | **PRESENT**, not wired to endpoints (§3) | reused for answer generation once tools exist |
| Prompt management | `feature-012` — planned | **ABSENT** (§3) | no dependency: CAP-001 owns its product prompts; `feature-012` is Research-specific and proceeds independently |
| Run persistence / execution / run API | `feature-013`–`015` — planned | **ABSENT** (§4) | **not a dependency**: CAP-001 v0.1 answers synchronously and excludes persistence (§4) |
| LLM error mapping to HTTP | `feature-016` — planned for `/run` | categories **PRESENT**, HTTP mapping **ABSENT** (§3) | the product change owns its own status mapping on the existing safe categories |
| Usage & cost control | `feature-017` — planned | capture **PRESENT**, cost **ABSENT** (§3) | not a dependency: usage returns in the response body; cost only if supportable — RUB policy unresolved |
| Observability / request logs | `feature-019` — planned | **ABSENT** (§6) | not a blocker: v0.1 trace lives in the response body (§6) |
| Platform search provider | MVP 0.3 — not chosen | **ABSENT** | TMDB is a product-owned data source; it does not preempt the platform search decision |

**Reuse as-is** (no change required; regression check = the 384-test suite of §7
stays green): the layering and import direction (§2), router-level API-key
authorization (§2, §6), the error envelope (§6), the `Settings` configuration
pattern (§6), the disposable-PostgreSQL test gate and offline fakes (§1, §7), and
the release path (§7).

**Proposed shared changes** — each with owner, reason and regression check:

| Change | Owner | Reason it is required | Regression check |
|---|---|---|---|
| Tool-capable extension of the `llm-provider` contract (tool schemas, tool calls in request/result, adapter and fake support) | Platform, as its own OpenSpec change after this audit archives | CAP-001's core value is model-selected tool calls; the contract is deliberately text-only today (§3, feature-010 design) and building tools inside the product change would fork the contract | additive fields with defaults: the text-only path, all existing contract/adapter tests and offline CI stay green |
| Movie route, request/response contract, TMDB adapter, tool allowlist with server validation, bounded loop, grounded answer with in-body trace | Product (CAP-001 change, MOV-001…015) | the product capability itself; nothing of it exists today (§3) | its own spec delta and tests, plus the §7 baseline |

**Dependency order:** archive this audit → the tool-capable contract extension
(platform change) → the CAP-001 product change (M0 contract first, per its stage
table). Platform `feature-012`…`feature-020` proceed on their own order; none of
them blocks CAP-001 v0.1, and CAP-001 does not expand their scope. No speculative
change is created for hypothetical needs (persistent history, request logging,
quota machinery) — each is recorded as deferred in §4 and §6.

The decision itself — H1, H2, the route and the draft contract — is recorded in
[ADR 0002](../adr/0002-movie-research-integration.md); this section is its
evidence.
