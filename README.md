# AI Researcher

An API-first service that runs research tasks submitted by users. The product is a
REST API — there is no frontend, and the service is meant to be driven by any external
client (Next.js, NestJS, a CLI, another service).

The core idea is a reusable **Research Agent** that stays independent of any specific
LLM, search provider or interface.

> **Status: MVP 0.1 in progress.** The project skeleton is in place — the uv-managed
> toolchain, the locked dependencies and the application package layout. There is no
> application code yet: the FastAPI application arrives with `feature-002`.

## Documentation

| Document | What it covers |
|---|---|
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | The product, the technology stack, and the MVP 0.1–0.5 stages |
| [`docs/MVP_0.1.md`](docs/MVP_0.1.md) | The exact scope, contracts and acceptance criteria of MVP 0.1 |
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

## Planned API

All endpoints under `/api/v1`, protected by an API key sent in the `X-API-Key` header.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Liveness check |
| `GET` | `/health/ready` | Readiness check, probes the database |
| `POST` | `/api/v1/research` | Create a research task |
| `GET` | `/api/v1/research` | List research tasks |
| `GET` | `/api/v1/research/{id}` | Get one research task |
| `DELETE` | `/api/v1/research/{id}` | Delete a research task |

The full request/response contract is specified in [`docs/MVP_0.1.md`](docs/MVP_0.1.md) §7.

## Getting started

The project installs and lints today; the application itself is still to come, so there
is no server to start yet.

```bash
uv sync                 # create .venv from uv.lock
uv run ruff check .     # lint
```

Once the application exists, the intended workflow is:

```bash
cp .env.example .env    # fill in DATABASE_URL and API_KEY
uv run alembic upgrade head
uv run fastapi dev
```

Swagger UI will be at `http://127.0.0.1:8000/docs`.

## Contributing

Changes are managed with [OpenSpec](https://github.com/Fission-AI/OpenSpec): a change is
proposed as a spec update first, reviewed, then implemented and archived. See
[`docs/openspec-workflow.md`](docs/openspec-workflow.md) for the operating loop and
[`AGENTS.md`](AGENTS.md) for the rules.
