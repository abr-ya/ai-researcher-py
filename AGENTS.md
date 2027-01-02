# AGENTS.md

Technical memo about the project for agents and developers. User documentation lives in `README.md`.

This file is the single source of truth for how agents and developers work in this repository. `CLAUDE.md` imports it.

## 1. What this is and the current state

- **AI Researcher** is an API-first service that runs research tasks submitted by users. The
  product is a REST API; there is no frontend, and the service must stay usable by any
  external client (Next.js, NestJS, CLI, other services).
- The service is deliberately decoupled from a specific LLM, a specific search provider and a
  specific interface. The Research Agent is the reusable core; the transport is REST.
- **Current state: Platform MVP 0.1 is complete and deployed.** Platform MVP 0.2 is the
  current planned stage. Movie Research CAP-001 v0.1 is the approved first Product Track MVP.
  Math Tutor v0.1 is complete on the accepted protected production deployment, with
  MT01–20 evidence and controlled release recorded in archived `feature-038`.
  Math Tutor v0.2 learner UX is implemented locally in archived `feature-039`; the CAP-001
  Movie Research v0.2 UI remains proposed, followed by English Tutor MVP 0.1. The tracks
  have independent numbering. The service runs
  locally and in a container, and it answers publicly at `https://31.187.73.201.sslip.io`: the app factory,
  settings, health endpoints, the database layer with Alembic migrations, the research CRUD API,
  API key authorization, the error contract, the test suite, the Docker image, the GitHub Actions
  pipeline and the VPS deployment are all in place.
- Repository: `master` branch, remote `origin` is configured
  (`git@github.com:abr-ya/ai-researcher-py.git`) and in sync with the local branch.
  Start every change from an up-to-date `master`; `git pull --ff-only` is allowed at that
  point. `git push`, pull requests and merges happen only on explicit request.
- CI runs since `feature-009` on every push to `master` and every pull request against it.
  After a successful CI run for a `master` push, the separate release workflow publishes the
  verified image to GHCR and deploys its digest automatically. The manual fallback and recovery
  procedure are in `docs/ci-cd/deployment.md`; the test suite runs against disposable PostgreSQL.

Do not assume anything about the codebase from another project. This repository used to sit
next to an unrelated Node.js/Express service; its files are gone, and nothing from it applies here.

### Where the truth lives

| Question | Source of truth |
|---|---|
| What is the product and where is it going? | `docs/ROADMAP.md` |
| What is the general Researcher vision and stage scope? | `docs/capabilities/researcher/product-vision.md`, `docs/capabilities/researcher/roadmap.md` |
| What exactly must MVP 0.1 deliver? | `docs/MVP_0.1.md` |
| How does the system behave today? | `openspec/specs/` |
| What is being built right now? | `openspec/changes/` (also `openspec list`) |
| What is queued but not started? | `openspec/backlog.md` |
| What is planned for Platform MVP 0.2? | `docs/MVP_0.2_BACKLOG.md` |
| What is planned for Product CAP-001 Movie Research v0.1? | `docs/capabilities/movie-research/cap-001-movie-research-v0.1-backlog.md` |
| What is Movie Research's product vision? | `docs/capabilities/movie-research/product-vision.md` |
| What is proposed for Product CAP-001 Movie Research v0.2 UI? | `docs/capabilities/movie-research/cap-001-movie-research-v0.2-ui-backlog.md` |
| What is the Math Tutor v0.1 scope and release status? | `docs/capabilities/math-tutor/mvp-0.1.md`, `docs/capabilities/math-tutor/mvp-0.1-todo.md` |
| What is planned for Math Tutor v0.2 learner UX? | `docs/capabilities/math-tutor/mvp-0.2-learner-ux-backlog.md` |
| What informs CAP-001 integration? | `docs/architecture/architecture-audit-backlog.md`, `docs/architecture/parallel-development-plan.md` |
| How does internal movie tool execution work? | `docs/architecture/movie-tool-execution.md` |
| How was automatic deployment built and verified? | `docs/reports/automatic-deployment-completion-2026-12-19.md`, `docs/ci-cd/auto-deploy-roadmap.md`, `docs/ci-cd/auto-deploy-backlog.md` |
| What is planned for automatic demo deployment? | `docs/ci-cd/automatic-demo-deployment-backlog.md` |
| How do agents and developers work here? | this file |
| What does a client receive from the API? | `docs/api-contract.md` (published bodies); `openspec/specs/` (behavior) |
| How is one change driven end to end? | `docs/openspec-workflow.md` |
| How do I use the API once it exists? | `README.md` |

When two of these disagree, the OpenSpec data wins and the other document is corrected.

## 2. Stack

| Component | Technology |
|---|---|
| Language | Python 3.13 (pinned via uv; the machine's system Python may be newer — never rely on it) |
| Backend | FastAPI |
| Package manager | uv (lockfile `uv.lock` is committed) |
| Data validation | Pydantic v2 |
| Configuration | pydantic-settings (environment variables) |
| ORM | SQLAlchemy 2.x, **synchronous** with psycopg 3 |
| Migrations | Alembic (the only way the schema changes) |
| Database | Neon PostgreSQL (SSL connection string) |
| Testing | pytest + FastAPI TestClient / httpx |
| Lint | Ruff |
| Containerization | Docker |
| Deployment | VPS + Docker Compose + reverse proxy + HTTPS |
| CI | GitHub Actions |
| Change management | OpenSpec (`openspec/` workspace) |

LLM path for Platform MVP 0.2: polza.ai gateway via the OpenAI SDK, with
`deepseek/deepseek-v4.1-flash-1214` as the primary model per `docs/adr/0001-llm-provider-polza-openai-sdk.md`.
Search provider: not chosen yet (MVP 0.3).
Background tasks: Redis + worker starting at MVP 0.4.

**Do not add an async database stack, an ORM abstraction layer, or an agent framework
(LangGraph) during MVP 0.1.** The stage boundary in `docs/MVP_0.1.md` §2 is a hard rule.

## 3. Architecture

The layering below is fixed by `docs/MVP_0.1.md` §4. Do not add layers or rename them.

```
app/
  main.py            FastAPI app factory, middleware, router mount, exception handlers
  api/v1/            HTTP endpoints only: router.py + one module per resource
  core/              config.py (settings), database.py (engine/session), security.py (API key)
  models/            SQLAlchemy models, one module per entity
  schemas/           Pydantic request/response schemas, one module per entity
  repositories/      SQLAlchemy queries and persistence
  services/          business logic and business rules
migrations/          Alembic environment and versions
tests/               pytest suite
```

Responsibilities:

- **API layer** — parse the request, validate input via Pydantic schemas, check
  authorization, shape the HTTP response. No business rules, no SQL.
- **Service layer** — business logic and business rules; calls the repository, never the ORM
  session directly.
- **Repository layer** — owns SQLAlchemy: queries, persistence, session use.
- **Models** — table definitions only.
- **Schemas** — the wire format only.

Do not create speculative abstractions. The split must make the next stage easier, not MVP 0.1
harder. If a module would have exactly one caller and one obvious implementation, inline it.

## 4. Data model

One entity at MVP 0.1: **Research** (`docs/MVP_0.1.md` §6).

| Field | Type | Notes |
|---|---|---|
| `id` | UUID | PostgreSQL `UUID` type; generated by the application, not the database |
| `title` | VARCHAR(255) | required, non-empty |
| `task` | TEXT | required, non-empty |
| `status` | VARCHAR(30) | `created` only at MVP 0.1 |
| `created_at` | TIMESTAMPTZ | set on create |
| `updated_at` | TIMESTAMPTZ | refreshed on every update |

Statuses `queued`, `running`, `completed`, `failed` arrive with MVP 0.4. All timestamps are
stored in UTC.

## 5. API contracts

Everything below is fixed by `docs/MVP_0.1.md` §7 and must not be changed silently — the
acceptance criteria in §16 are checked against it.

Base prefix `/api/v1`:

| Method | Path | Success | Notes |
|---|---|---|---|
| `POST` | `/api/v1/research` | `201` | body `{ title, task }` |
| `GET` | `/api/v1/research` | `200` | `?limit=&offset=`, sorted `created_at DESC`, body `{ items, total, limit, offset }` |
| `GET` | `/api/v1/research/{id}` | `200` / `404` | full research record |
| `DELETE` | `/api/v1/research/{id}` | `204` / `404` | `204` carries no body |

Health endpoints live at the root, **not** under `/api/v1`:

| Method | Path | Success | Notes |
|---|---|---|---|
| `GET` | `/health` | `200` `{"status":"ok"}` | liveness — the app process answers |
| `GET` | `/health/ready` | `200` `{"status":"ready","database":"connected"}` | readiness — also probes the database; `503` when the database is unreachable |

Status codes in use: `200`, `201`, `204`, `400`, `401`, `404`, `422`, `500`, `503`.

Responses use `{"id": ...}` for research records — never `_id`, never `__v`. List responses
always carry the `items` / `total` / `limit` / `offset` envelope, so adding pagination later
does not break clients.

Errors use one published envelope, `{"error": {"code", "message", "details"?}}`, and must
never leak a stack trace, an exception message, a SQL statement, a host or a secret. The
bodies, the status-to-code table and the examples live in `docs/api-contract.md`; the
normative behavior is the `error-contract` capability in `openspec/specs/`.

## 6. Authorization

API Key only at MVP 0.1 (`docs/MVP_0.1.md` §8):

- The key lives in the `API_KEY` environment variable; the client sends it in the
  `X-API-Key` header.
- A missing or wrong key ⇒ `401`.
- `/health` and `/health/ready` are **not** protected.
- The key must never appear in logs, in error bodies, or in the repository.
- The check belongs in the API layer as a FastAPI dependency — `core/security.py`.

Multi-user accounts, roles and JWT are explicitly out of scope for MVP 0.1.

## 7. Configuration

Settings come from the environment through pydantic-settings (`core/config.py`):

```env
APP_ENV=development
APP_NAME=AI Researcher
API_V1_PREFIX=/api/v1
DATABASE_URL=
API_KEY=
LOG_LEVEL=INFO

LLM_ENABLED=false
LLM_PROVIDER=polza
LLM_BASE_URL=https://polza.ai/api/v1
LLM_API_KEY=
LLM_MODEL=deepseek/deepseek-v4.1-flash-1214
LLM_TIMEOUT_SECONDS=30
LLM_MAX_OUTPUT_TOKENS=2000
LLM_TEMPERATURE=
```

- `.env.example` holds every variable with no real values; it is committed.
- Real `.env` files are git-ignored and never committed.
- The Neon connection string is never hardcoded in source; it arrives through `DATABASE_URL`.
- `DATABASE_URL` must include SSL (`?sslmode=require`).
- `TEST_DATABASE_URL` is not an application setting: only the test suite reads it, from the
  environment (§8).
- LLM calls are disabled by default, so the service and the Research API start without a
  provider credential. An enabled configuration is validated before any client exists:
  provider `polza`, an `https` base URL, a non-empty model and key, a positive finite deadline,
  a positive output limit and, when set, a temperature in `[0, 2]`. Blank LLM text settings
  mean the documented defaults only while disabled; they are rejected when enabled.
- `LLM_API_KEY` is a `SecretStr` like the other secrets: never printed, logged, placed in an
  error message or committed. Tests use a fake key and a mocked HTTP transport.

## 8. Running and verifying

Toolchain (uv manages the interpreter and the environment — do not use a global venv):

```bash
uv sync                 # create .venv from uv.lock
uv run fastapi dev      # dev server on http://127.0.0.1:8000
uv run ruff check .     # lint
uv run alembic upgrade head

# the test suite: one disposable PostgreSQL, started and removed around the run
docker compose -f docker/compose.test.yml up -d
export TEST_DATABASE_URL='postgresql+psycopg://research:research@127.0.0.1:5433/research_test'
uv run pytest
docker compose -f docker/compose.test.yml down
```

`uv run fastapi dev` serves the health endpoints and the Swagger UI at
`http://127.0.0.1:8000/docs`. `uv run alembic upgrade head` applies the migrations to the
database named by `DATABASE_URL`, and the research endpoints read and write that schema.

`uv run pytest` refuses to start without `TEST_DATABASE_URL`: `tests/conftest.py` stops the
run in `pytest_configure` and never falls back to `DATABASE_URL` or `.env`. The session
fixture brings the test database to the Alembic head through the production migration path,
and the research table is truncated before and after every test. The cluster of
`docker/compose.test.yml` lives in `tmpfs`, so `down` discards it.

Production image:

```bash
docker build -f docker/Dockerfile -t ai-researcher:0.1.0 .
docker run --rm -p 127.0.0.1:8000:8000 --env-file .env ai-researcher:0.1.0

# the deployment shape: one service, the database in Neon
export DATABASE_URL='postgresql+psycopg://...?sslmode=require'
export API_KEY='<key>'
docker compose up -d --build
docker compose down
```

The image installs the runtime dependencies with `uv sync --locked --no-dev` and runs as the
`app` user (uid 10001). Its entrypoint does not migrate: a release runs `alembic upgrade head` when needed
once through a one-off container from the candidate image (`ops/deploy.sh`) before the service
switches, so an ordinary start or restart never touches the schema. `docker-compose.yml`
publishes port 8000 on the loopback interface only, requires `DATABASE_URL` and `API_KEY`,
restarts the container on failure and checks `/health/ready`; `compose.prod.yml` is its
digest-image twin (`image: ${IMAGE_DIGEST:?}`, no `build`) for releases.

Manual smoke checks against a running server:

```bash
curl -s http://127.0.0.1:8000/health
curl -s http://127.0.0.1:8000/health/ready
curl -s -X POST http://127.0.0.1:8000/api/v1/research \
  -H 'Content-Type: application/json' -H 'X-API-Key: <key>' \
  -d '{"title":"History of Prague","task":"Research the history of Prague"}'
curl -s http://127.0.0.1:8000/api/v1/research -H 'X-API-Key: <key>'
```

The research endpoints answer under `/api/v1` and require the key: a request without the
`X-API-Key` header must return `401` — that is the check that authorization is actually
wired, not merely defined. `/health` and `/health/ready` stay open, and a service without a
configured `API_KEY` answers `401` on every versioned call instead of accepting anonymous
writes.

Tests must never touch the production Neon database. The suite takes its database from
`TEST_DATABASE_URL`, refuses to start when the variable is absent and never falls back to
`DATABASE_URL` or `.env`; the test database is the disposable PostgreSQL of
`docker/compose.test.yml`. The schema of that database is built by the same Alembic
migrations as production, and the research table is truncated between tests. The
development database is the `dev` branch of the project's Neon database — production is
the `main` branch — and every migration is applied to and verified on `dev` before the
release applies it to production (`docs/ci-cd/deployment.md` §9).

CI (`.github/workflows/ci.yml`) runs the same steps on every push to `master` and every pull
request against it: `uv sync --locked`, `uv run ruff check .`, `uv run pytest` against a
`postgres:17-alpine` service container. This check pipeline stays secret-free, read-only and
non-deploying: it cannot reach Neon. `tests/test_ci_workflow.py` asserts that contract. The exact
action versions are pinned (`actions/checkout@v7.0.1`, `astral-sh/setup-uv@v10.4.2`) and move
only on purpose. The separate `.github/workflows/release.yml` publishes and deploys only the
head SHA of a successful CI run for a push to `master`, never a pull request. Its deploy
credential is scoped to the `production` GitHub Environment; application secrets
(`DATABASE_URL`, `API_KEY`) stay on the VPS. The manual digest release remains available in
`docs/ci-cd/deployment.md` §8. The completed initiative is recorded in
`docs/reports/automatic-deployment-completion-2026-12-19.md`.

LLM adapter checks: `uv run pytest tests/test_llm_adapter.py tests/test_config.py
tests/test_llm_contract.py -q` runs fully offline through the real OpenAI SDK and
`httpx2.MockTransport`; no test reaches the provider. A live call is a separate, budgeted manual
gate with a development key — never part of the suite or CI. The 2026-12-20 live check is
recorded in the `feature-011-first-adapter` Verification table; from the build host `polza.ai`
was reachable only through a SOCKS tunnel on the VPS, with the key never leaving the host.

The contract also supports tool-capable generation (`LLMToolDefinition`, `LLMToolCall`,
`LLMAssistantToolCalls`, `LLMToolResult`): optional tool declarations and ordered continuation
messages whose selected calls stay untrusted raw data. The adapter transports them and never
executes a tool, parses arguments or chooses one — validation, execution and the allowlist
belong to the caller (CAP-001 Movie Research).

## 9. Change rules

- Follow the OpenSpec loop in `docs/openspec-workflow.md` for every change: branch, proposal,
  per-stage commit approval, manual checks, archive. The user approves commits.
- Commit `uv.lock`; ignore `.venv`, `__pycache__`, `.env`, `.pytest_cache`, `.ruff_cache`.
- Never commit secrets — `.env`, `DATABASE_URL`, `API_KEY`.
- Do not create tables with `create_all()` in a production startup path. All schema changes
  go through Alembic.
- Keep the API / service / repository separation. A route handler that touches the ORM
  session directly is wrong.
- Keep the response contracts in §5 exactly. If a change alters them, it needs a spec delta
  and an explicit decision in the proposal — not a quiet edit.
- Do not implement functionality reserved for a later stage. If MVP 0.1 needs it, it does not
  belong in MVP 0.1.
- Write tests with the change, in the same commit stage. A change with untested behavior is
  not ready to archive.
- Keep the layer of a change explicit in the proposal: `api`, `db`, `auth`, `research`,
  `deploy`, `ci`, `docs`.
- Keep the CI check pipeline secret-free, read-only and non-deploying: it uses its own PostgreSQL
  service and never receives `DATABASE_URL`, an API key or a repository secret. Only a separate
  release workflow for a verified `master` push may use an Environment-scoped deploy credential;
  application secrets remain on the VPS. Any broader secret use needs an explicit decision.
- Be careful not to overwrite unrelated user changes in this repository.
- For a Product Track MVP, keep a short `mvp-<version>-todo.md` in its capability folder to
  monitor progress across OpenSpec changes: one checkbox per product backlog task, grouped by
  milestone, with dependencies and a dated evidence/result log. Keep detailed requirements in
  the product backlog/spec and implementation checkboxes in the active OpenSpec `tasks.md`;
  mark a product checkbox done only after its outcome has verified evidence.

### Open questions to settle in a spec, not in code

None. The three questions of MVP 0.1 are settled: the error bodies by the `error-contract`
capability (`docs/api-contract.md`), the health placement by `service-health`, and the
pagination bounds by `research-api`.

## 10. OpenSpec workflow and backlog

- The workspace is initialized in `openspec/`: `config.yaml` (schema `spec-driven`, with the
  project context in the `context` field), `specs/`, `changes/`.
- `openspec/specs/` describes current behavior, `openspec/changes/` holds work in flight,
  `openspec/changes/archive/` holds completed changes. All OpenSpec artifacts are written in
  **English**, and the product documentation under `docs/` is English as well.
- `openspec/backlog.md` is a planning index for **proposed** work. It is not an OpenSpec
  artifact and is not read by the CLI.
- Before proposing work: check the backlog, use the lowest unused ID for the matching prefix
  (`feature-`, `bug-`, `debt-`, `refactor-`, `research-`, `ops-`), and keep the same kebab name
  for the change directory, the git branch and the proposal title.
- Update the backlog row to `In Progress` only when the change directory exists, and to `Done`
  only after archiving. `openspec list` is authoritative for what is active; fix the backlog if
  they disagree.
- Keep at most one `In Progress` backlog row at a time. Platform and Product have independent
  stage numbering, but this workflow rule still applies to OpenSpec changes.
- Do not duplicate README / AGENTS / spec content in the backlog. Requirements, design and
  tasks belong in the OpenSpec change artifacts.
- MVP 0.1 is decomposed into the backlog rows `feature-001` … `feature-009`, `ops-001` and
  `ops-002`. Follow that order — later rows depend on earlier ones.

## 11. Deployment

The service runs on the VPS `31.187.73.201` at `https://31.187.73.201.sslip.io`: Docker Compose
runs the container from a checkout of `master` in `/opt/ai-researcher` — a release deploys a
verified GHCR image digest through `compose.prod.yml`, and the source-built `docker-compose.yml`
stack stays as the emergency route. The host Nginx terminates
TLS with a Let's Encrypt certificate for the `sslip.io` name, and the database stays in Neon.
`docs/ci-cd/deployment.md` is the runbook — provisioning, secrets, the release procedure, operating
commands, rollback and limits; `docs/ci-cd/https-without-domain.md` explains the certificate; and
`ops/smoke-test.sh` is the release gate.

What the deployment consists of (`docs/MVP_0.1.md` §12):

- `docker/Dockerfile` — a multi-stage build that installs the locked dependencies, contains no
  secret, and runs as the non-privileged `app` user.
- `docker/entrypoint.sh` — `exec` of the server; migrations are a release step, never startup
  behavior.
- `docker-compose.yml` — one application service, `DATABASE_URL` and `API_KEY` required,
  restart on failure, readiness health check, a 30-second stop grace period, and port 8000
  bound to the loopback interface. `compose.prod.yml` — the same service with
  `image: ${IMAGE_DIGEST:?}` and no `build`: the file a release runs.
- `ops/deploy.sh` — the guarded manual release: digest-only image gate, host lock, disk
  preflight, atomic state in `.deploy/` (git-ignored), measured pull, one-off migration with
  a schema-compatibility gate (`--rollback-compatible` requires a dev-branch proof),
  `compose up --no-build`, bounded readiness/health/release-smoke verification, conditional
  rollback that never hides a failed release, and retention limited to this project's unused
  GHCR images. The short `ops/tests/deploy-check.sh --core` gate passed 20/20 and the
  extended `ops-013` matrix passed 61/61 on a separate Linux Docker host (2026-12-19).
- `ops/nginx/ai-researcher.conf` — the tracked site file: port 80 redirects to HTTPS, port 443
  proxies to the container. Certbot issues and renews the certificate outside it
  (`certonly --standalone` with stop/start hooks), so the file in the repository and the file on
  the server stay identical.
- Secrets live in `/opt/ai-researcher/.env` on the server (mode `600`), never in the image and
  never in the repository.
- PostgreSQL stays in Neon and is never containerized.

A successful `master` CI run triggers `.github/workflows/release.yml`, which publishes the
verified digest and invokes the restricted VPS trigger. The manual fallback is
`git pull --ff-only` on the server, then
`ops/deploy.sh 'ghcr.io/abr-ya/ai-researcher-py@sha256:<digest from the publish job>'` — the
same guarded path that migrates, switches, verifies, rolls back on failure and records everything
in `.deploy/`. The full procedure, recovery steps and the source-built emergency route are
`docs/ci-cd/deployment.md` §8; `ops/smoke-test.sh --release` is the bounded release gate and
`sudo env BASE=https://31.187.73.201.sslip.io ops/smoke-test.sh` remains the runbook
maintenance check. The host is shared with other projects, so its SSH and firewall policy is
not touched by this deployment; that decision is `debt-003-shared-host-ssh-hardening`.
