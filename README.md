# AI Researcher

An API-first service that runs research tasks submitted by users. The product is a
REST API — there is no frontend, and the service is meant to be driven by any external
client (Next.js, NestJS, a CLI, another service).

The core idea is a reusable **Research Agent** that stays independent of any specific
LLM, search provider or interface.

> **Status: MVP 0.1 in progress.** The service starts and answers: the FastAPI app
> factory, the settings module and the two health endpoints are in place. The database
> layer, the Research endpoints and the API key arrive with the next changes.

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

The health endpoints sit at the root of the service and need no API key. The rest lives
under `/api/v1` and is protected by an API key sent in the `X-API-Key` header.

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Liveness check — available now |
| `GET` | `/health/ready` | Readiness check, probes the database — available now |
| `POST` | `/api/v1/research` | Create a research task |
| `GET` | `/api/v1/research` | List research tasks |
| `GET` | `/api/v1/research/{id}` | Get one research task |
| `DELETE` | `/api/v1/research/{id}` | Delete a research task |

The full request/response contract is specified in [`docs/MVP_0.1.md`](docs/MVP_0.1.md) §7.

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
`http://127.0.0.1:8000/docs`.

To point the service at a database, copy the example environment file and fill it in:

```bash
cp .env.example .env    # DATABASE_URL and API_KEY
```

The schema of that database is built by Alembic from the same `DATABASE_URL`:

```bash
uv run alembic upgrade head    # create or update the schema
uv run alembic current         # print the revision the database is on
```

Alembic reads the connection string from the application settings, so `alembic.ini` holds
no URL. No endpoint reads or writes the database yet — the CRUD API arrives with the next
change.

## Tests

```bash
uv run pytest           # the suite needs no database today
uv run ruff check .     # lint
```

The test database — a separate local PostgreSQL container — arrives with the
cross-cutting test suite; until then the tests must not open a connection to any
configured database.

## Contributing

Changes are managed with [OpenSpec](https://github.com/Fission-AI/OpenSpec): a change is
proposed as a spec update first, reviewed, then implemented and archived. See
[`docs/openspec-workflow.md`](docs/openspec-workflow.md) for the operating loop and
[`AGENTS.md`](AGENTS.md) for the rules.
