# AI Researcher

[![CI](https://github.com/abr-ya/ai-researcher-py/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/abr-ya/ai-researcher-py/actions/workflows/ci.yml)

An API-first service that runs research tasks submitted by users. The product is a
REST API — there is no frontend, and the service is meant to be driven by any external
client (Next.js, NestJS, a CLI, another service).

The core idea is a reusable **Research Agent** that stays independent of any specific
LLM, search provider or interface.

> **Status: MVP 0.1 complete and deployed** at `https://31.187.73.201.sslip.io`. The
> FastAPI app factory, the settings module, the health endpoints, the database layer with its
> migrations, the research CRUD API protected by the API key, the error contract, the test
> suite, the container image and the deployment are all in place. The MVP 0.1 report is
> [`docs/mvp-0.1-report-2026-12-13.md`](docs/mvp-0.1-report-2026-12-13.md);
> [automatic deployment](docs/reports/automatic-deployment-completion-2026-12-19.md) was
> completed later.

## Documentation

| Document | What it covers |
|---|---|
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | The product, the technology stack, and the MVP 0.1–0.5 stages |
| [`docs/MVP_0.1.md`](docs/MVP_0.1.md) | The exact scope, contracts and acceptance criteria of MVP 0.1 |
| [`docs/mvp-0.1-report-2026-12-13.md`](docs/mvp-0.1-report-2026-12-13.md) | What MVP 0.1 delivered, how to verify and operate it, and the inputs for MVP 0.2 |
| [`docs/api-contract.md`](docs/api-contract.md) | What a client receives: successful bodies, the error envelope and the status-to-code table |
| [`docs/architecture/movie-tool-execution.md`](docs/architecture/movie-tool-execution.md) | The internal contract and limits of bounded model-selected movie tool execution |
| [`docs/ci-cd/docker-installation.md`](docs/ci-cd/docker-installation.md) | Installing Docker on Linux Mint 21 and Windows 10/11 to run the test database |
| [`docs/ci-cd/deployment.md`](docs/ci-cd/deployment.md) | The deployment runbook: provisioning, secrets, the release procedure, operations and rollback |
| [`docs/ci-cd/auto-deploy-roadmap.md`](docs/ci-cd/auto-deploy-roadmap.md) | The completed automatic deployment design and its [change record](docs/ci-cd/auto-deploy-backlog.md) |
| [`docs/reports/automatic-deployment-completion-2026-12-19.md`](docs/reports/automatic-deployment-completion-2026-12-19.md) | The automatic deployment completion report: release evidence, recovery checks and remaining limits |
| [`docs/openspec-workflow.md`](docs/openspec-workflow.md) | How one change is planned, implemented, verified and archived |
| [`AGENTS.md`](AGENTS.md) | Technical memo for agents and developers |
| [`openspec/backlog.md`](openspec/backlog.md) | What is queued but not started |

## Stack

| Component | Technology |
|---|---|
| Language | Python 3.13 |
| Backend | FastAPI |
| Package manager | uv |
| Validation | Pydantic v2 |
| ORM | SQLAlchemy 2.x (synchronous, psycopg 3) |
| Migrations | Alembic |
| Database | Neon PostgreSQL |
| Testing | pytest |
| Containerization | Docker |
| Deployment | VPS + Docker Compose + reverse proxy + HTTPS |
| CI | GitHub Actions |

## API

The health endpoints sit at the root of the service and need no API key. Everything under
`/api/v1` requires the key: the client sends it in the `X-API-Key` header, and a request
without the key, with a key that differs, or to a service that has no key configured answers
`401`.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Liveness check |
| `GET` | `/health/ready` | Readiness check, probes the database |
| `POST` | `/api/v1/research` | Create a research task |
| `GET` | `/api/v1/research` | List research tasks, `?limit=` 1..100 (default 20) and `?offset=` (default 0) |
| `GET` | `/api/v1/research/{id}` | Get one research task, `404` when it does not exist |
| `DELETE` | `/api/v1/research/{id}` | Delete a research task, `204` or `404` |
| `POST` | `/api/v1/movie-research` | Search movie candidates by `title` and optional `year`; up to ten items |
| `POST` | `/api/v1/movie-research/query` | Answer a movie `query` (1–500 characters) with a grounded `answer` and `sources`; bounded execution, `503` when the LLM or movie data is disabled or a budget is exhausted |

A create and a list, against a running service with a migrated database and a configured
key:

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/research \
  -H 'Content-Type: application/json' \
  -H "X-API-Key: $API_KEY" \
  -d '{"title":"History of Prague","task":"Research the history of Prague"}'

curl -s 'http://127.0.0.1:8000/api/v1/research?limit=20&offset=0' \
  -H "X-API-Key: $API_KEY"
```

The same request without the header answers `401` and performs nothing:

```bash
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8000/api/v1/research
# 401
```

Every failed answer uses one JSON envelope, for example
`{"error": {"code": "unauthorized", "message": "Invalid or missing API key"}}`. The complete
request and response contract — successful bodies, the error envelope and the
status-to-code table — is in [`docs/api-contract.md`](docs/api-contract.md). The
product-level requirements stay in [`docs/MVP_0.1.md`](docs/MVP_0.1.md) §7.

## Demo client (Math Tutor)

The Math Tutor demo shell lives in [`demo/`](demo/README.md). It is a standalone
React + TypeScript + Vite client and is not part of the FastAPI application, the API image,
or `uv.lock`. It builds with the `/demo/` base and calls only same-origin relative paths:

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/demo/v1/session` | Tester sign-in with `username` and `secret`; sets the HttpOnly `demo_session` cookie |
| `GET` | `/api/demo/v1/session` | Restore the signed-in or suspended state (protected probe) |
| `DELETE` | `/api/demo/v1/session` | Sign out and clear the cookie |

Every `/api/demo/*` route requires the service `X-API-Key` in addition to the tester session
where applicable. The browser never holds that key: in deployment Nginx's `/api/demo/`
gateway injects it server-side from a host-only snippet. With `DEMO_SESSION_SECRET` empty the
rest of the service works while every demo route fails closed with `503`.

The demo client is served on the same HTTPS origin: `/demo/login/` and `/demo/assets/` are
public, while `/demo/` requires a `demo_session` cookie and otherwise redirects to the login
page. Tester provisioning, the session secret, the gateway snippet and versioned UI
publishing/rollback are documented in
[`docs/ci-cd/deployment.md`](docs/ci-cd/deployment.md) (§7a and §10).

Local checks and production build (Node.js and npm, fully offline from the committed
lockfile):

```bash
cd demo
npm ci
npm test
npm run build
```

## Getting started

```bash
uv sync                 # create .venv from uv.lock
uv run fastapi dev      # start the development server on http://127.0.0.1:8000
```

The service answers its health endpoints right away:

```bash
curl -s http://127.0.0.1:8000/health
# {"status":"ok"}

curl -s http://127.0.0.1:8000/health/ready
# {"status":"not_ready","database":"not_configured"}
```

The second answer is expected until a database is configured — the readiness endpoint
never reports readiness without a working connection. Swagger UI is at
`http://127.0.0.1:8000/docs`; its "Authorize" field takes the API key.

To point the service at a database and a key, copy the example environment file and fill in
both values:

```bash
cp .env.example .env    # DATABASE_URL and API_KEY
```

`API_KEY` is required: a machine that leaves it empty still answers the health endpoints,
but every call under `/api/v1` answers `401` until the value is set. The key is a secret —
it stays in `.env`, never in the repository.

The schema of that database is built by Alembic from the same `DATABASE_URL`:

```bash
uv run alembic upgrade head    # create or update the schema
uv run alembic current         # print the revision the database is on
```

Alembic reads the connection string from the application settings, so `alembic.ini` holds
no URL. The research endpoints read and write the schema these migrations build.

## LLM provider

The first LLM adapter talks to the polza.ai gateway through the OpenAI SDK
(`app/core/llm_polza.py`), behind the provider-neutral contract of `app/core/llm.py`. LLM calls
are off by default: the service starts and the Research API works without a provider
credential. The settings live in `.env`:

| Variable | Default | Meaning |
|---|---|---|
| `LLM_ENABLED` | `false` | Turns provider calls on; an enabled configuration is validated before any call |
| `LLM_PROVIDER` | `polza` | The gateway; `polza` is the only supported value |
| `LLM_BASE_URL` | `https://polza.ai/api/v1` | OpenAI-compatible endpoint; must be `https` when enabled |
| `LLM_API_KEY` | empty | Provider credential; required when enabled and masked wherever settings are printed |
| `LLM_MODEL` | `deepseek/deepseek-v4.1-flash-1214` | Default model of the adapter; a caller's request model is preserved |
| `LLM_TIMEOUT_SECONDS` | `30` | Deadline of one generation call |
| `LLM_MAX_OUTPUT_TOKENS` | `2000` | Output cap of one call |
| `LLM_TEMPERATURE` | empty | Optional sampling temperature, 0–2 |

Blank `LLM_PROVIDER`, `LLM_BASE_URL` or `LLM_MODEL` mean the documented default while LLM calls
are disabled; they are rejected when LLM calls are enabled. A generation request is sent once
— the SDK retries are disabled because an interrupted call may already be billable — and
provider failures become the safe categories of `app/core/llm.py` without raw bodies or
credentials.

The adapter is verified offline through the real SDK with a mocked transport:

```bash
uv run pytest tests/test_llm_adapter.py tests/test_config.py tests/test_llm_contract.py -q
```

A live provider call is a separate, budgeted gate with a development key; no test and no CI
job calls the provider. The dated re-verification is in
[`docs/adr/0001-llm-provider-polza-openai-sdk.md`](docs/adr/0001-llm-provider-polza-openai-sdk.md).

The contract also carries optional tool declarations and a continuation after an assistant
tool call. Selected calls are untrusted data: each keeps its raw argument string, even when
that string is not valid JSON, and the adapter only transports tools, calls and results — it
never executes a tool, parses its arguments or chooses one. Validation against an allowlist
and schema, execution bounds and the public movie endpoints belong to the CAP-001 Movie
Research change.

## Tests

The suite runs against a disposable PostgreSQL container. The run refuses to start without
`TEST_DATABASE_URL`, builds the schema with the production Alembic migrations and truncates
the `research` and `demo_testers` tables between tests.

```bash
docker compose -f docker/compose.test.yml up -d
export TEST_DATABASE_URL='postgresql+psycopg://research:research@127.0.0.1:5433/research_test'
uv run pytest
docker compose -f docker/compose.test.yml down

uv run ruff check .     # lint
```

The container keeps its cluster in `tmpfs`, so `down` discards every byte and nothing is
written into the repository. A plain `postgresql://` URL is accepted as well. The unit tests
keep their in-memory fakes and SQLite, but they run through the same gate, so any pytest run
needs the test database. The integration tests drive the real application against it.

Docker is not installed? See [`docs/ci-cd/docker-installation.md`](docs/ci-cd/docker-installation.md)
for Linux Mint 21 and Windows 10/11.

## Docker

The image is built from `uv.lock` and runs as an unprivileged user. It carries no settings:
`DATABASE_URL` and `API_KEY` arrive at run time. The entrypoint does not migrate — the schema
is applied once per release through a one-off container, never on startup.

```bash
docker build -f docker/Dockerfile -t ai-researcher:0.1.0 .
docker run --rm -p 127.0.0.1:8000:8000 --env-file .env ai-researcher:0.1.0
```

The compose file is the deployment shape of MVP 0.1: one service, the database in Neon.
Production runs its digest twin `compose.prod.yml` — the same service, built from a published image reference instead of the local source — and `ops/deploy.sh` drives it; see below.

```bash
export DATABASE_URL='postgresql+psycopg://<user>:<password>@<host>/<database>?sslmode=require'
export API_KEY='<key>'
docker compose up -d --build
docker compose ps                      # wait for "healthy"
curl -s http://127.0.0.1:8000/health/ready
docker compose down
```

Compose names a missing `DATABASE_URL` or `API_KEY` instead of starting an unconfigured
service; both values may also live in a `.env` file next to the compose file. The API is
published on `127.0.0.1:8000` only — the production deployment puts a TLS-terminating proxy in
front of it, see below.

The database of the test suite is a separate container; see [Tests](#tests).

## Deployment

Production is one VPS running the compose stack behind a host Nginx that terminates TLS, with
the database in Neon. The public address is `https://31.187.73.201.sslip.io`.

The whole procedure — server provisioning, the deploy user, secrets, the certificate, the
release steps, operating commands and rollback — is the runbook in
[`docs/ci-cd/deployment.md`](docs/ci-cd/deployment.md). The certificate needs no purchased domain; how and
why is argued in [`docs/ci-cd/https-without-domain.md`](docs/ci-cd/https-without-domain.md), and the site
configuration is tracked in [`ops/nginx/ai-researcher.conf`](ops/nginx/ai-researcher.conf).

A successful `master` CI run triggers `.github/workflows/release.yml`: it builds and publishes
the verified image to GHCR, then the restricted SSH trigger deploys its immutable digest on the
VPS. The manual fallback uses the same guarded release path:

```bash
cd /opt/ai-researcher
git pull --ff-only
ops/deploy.sh 'ghcr.io/abr-ya/ai-researcher-py@sha256:<digest>'
```

`ops/deploy.sh` runs the whole guarded release: it pulls the image by digest only, applies the
migration when needed as a release step, switches the compose stack, waits for readiness and container
health, runs the smoke gate and records the release in `.deploy/deploy-log.jsonl`. A failed
release attempts to restore the previous image when the schema allows it; if rollback fails,
it records the failure for manual recovery.

Port 80 answers only with a redirect to HTTPS; the container itself listens on the loopback
interface and is never reachable from outside.

## Continuous integration

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on every push to `master` and on
every pull request that targets it. The `checks` job on `ubuntu-24.04`:

1. installs uv and Python 3.13, with the uv cache keyed on `pyproject.toml` and `uv.lock`;
2. runs `uv sync --locked`, so a stale lockfile fails the build instead of resolving versions;
3. runs `uv run ruff check .`;
4. runs `uv run pytest` against a `postgres:17-alpine` service container on port 5433.

A second, secret-free `demo-client` job installs Node.js 24, runs `npm ci`, `npm test` and
`npm run build` in `demo/`. The CI check pipeline needs no secret: the database is its service
container, and the suite refuses to start without `TEST_DATABASE_URL`, so CI cannot reach
Neon. CI itself does not deploy. After a successful `master` push run, the separate
[release workflow](.github/workflows/release.yml) publishes and deploys the verified digest;
see the [runbook](docs/ci-cd/deployment.md) for the manual fallback and recovery.

The same checks locally, in the same order:

```bash
uv sync --locked
uv run ruff check .
docker compose -f docker/compose.test.yml up -d
export TEST_DATABASE_URL='postgresql+psycopg://research:research@127.0.0.1:5433/research_test'
uv run pytest
docker compose -f docker/compose.test.yml down
```

## Contributing

Changes are managed with [OpenSpec](https://github.com/Fission-AI/OpenSpec): a change is
proposed as a spec update first, reviewed, then implemented and archived. See
[`docs/openspec-workflow.md`](docs/openspec-workflow.md) for the operating loop and
[`AGENTS.md`](AGENTS.md) for the rules.
