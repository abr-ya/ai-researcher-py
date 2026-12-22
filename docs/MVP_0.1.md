# MVP 0.1 — First API

Specification of the first stage of the project. The cross-product picture is in
[ROADMAP.md](ROADMAP.md), later Researcher stages are in the
[Researcher stage roadmap](capabilities/researcher/roadmap.md), and the workflow for changes is in
[openspec-workflow.md](openspec-workflow.md), and the technical rules are in
[../AGENTS.md](../AGENTS.md).

The stage is split into individual OpenSpec changes; their list and order are in
[../openspec/backlog.md](../openspec/backlog.md) (`feature-001` … `feature-009`, `ops-001`).
This document defines **requirements**, not a task list: tasks live in the `tasks.md` of
each change.

## 1. Stage goal

Create the first working version of AI Researcher — a standalone backend service with a
REST API and persistent storage of research tasks.

AI functionality is not implemented at this stage.

The main task is to prepare an architectural foundation that allows AI, information
retrieval, and autonomous research mechanisms to be added gradually.

By the end of the stage the service must be deployed to a VPS and reachable over HTTPS.

## 2. MVP 0.1 boundaries

### In scope

- Python project.
- FastAPI.
- REST API under `/api/v1`.
- Neon PostgreSQL.
- SQLAlchemy.
- Alembic.
- Pydantic.
- CRUD for Research.
- Swagger/OpenAPI.
- Health check.
- Configuration through environment variables.
- Basic API Key authorization.
- Automated tests.
- Dockerfile.
- Deployment to a VPS.
- README with instructions.

### Out of scope

- LLM integration.
- AI agents.
- Internet search.
- Fetching and analyzing web pages.
- Report generation.
- Redis.
- Background Worker.
- LangGraph.
- Frontend.
- Multi-user system.
- Roles and complex permissions.

Functionality from later stages must not be implemented ahead of time.

## 3. Technology stack

| Component | Technology |
|---|---|
| Language | Python 3.13 |
| Backend | FastAPI |
| Package manager | uv |
| Validation | Pydantic v2 |
| ORM | SQLAlchemy 2.x |
| Migrations | Alembic |
| Database | Neon PostgreSQL |
| PostgreSQL driver | psycopg 3 |
| Testing | pytest |
| HTTP testing | FastAPI TestClient / httpx |
| Containerization | Docker |
| Deployment | VPS + Docker |
| CI | GitHub Actions |

Dependency versions must be pinned in `uv.lock`.

## 4. Application architecture

Use a modular structure with separation of responsibilities.

Main layers:

### API Layer

Responsible for:
- HTTP endpoints.
- Receiving requests.
- Validating input data.
- Building HTTP responses.
- Checking authorization.

### Service Layer

Responsible for:
- Business logic.
- Creating research.
- Retrieving and deleting research.
- Enforcing business rules.

### Repository Layer

Responsible for:
- Working with SQLAlchemy.
- Running queries against PostgreSQL.
- Persisting and retrieving entities.

### Models

SQLAlchemy database models.

### Schemas

Pydantic schemas for the API input and output data.

### Core

Shared application configuration, settings, and the database connection.

Do not create unnecessary abstractions. The separation must make further development easier,
not make the MVP harder.

## 5. Directory structure

Proposed structure:

```text
ai-researcher-py/
├── app/
│   ├── main.py
│   ├── api/
│   │   └── v1/
│   │       ├── router.py
│   │       ├── research.py
│   │       └── health.py
│   ├── core/
│   │   ├── config.py
│   │   ├── database.py
│   │   └── security.py
│   ├── models/
│   │   ├── __init__.py
│   │   └── research.py
│   ├── schemas/
│   │   ├── __init__.py
│   │   └── research.py
│   ├── repositories/
│   │   └── research.py
│   └── services/
│       └── research.py
├── migrations/
│   ├── versions/
│   └── env.py
├── tests/
│   ├── conftest.py
│   ├── test_health.py
│   └── test_research.py
├── docker/
│   └── Dockerfile
├── .github/
│   └── workflows/
│       └── ci.yml
├── docs/
│   ├── ROADMAP.md
│   ├── MVP_0.1.md
│   └── openspec-workflow.md
├── openspec/
│   ├── backlog.md
│   ├── config.yaml
│   ├── specs/
│   └── changes/
├── .env.example
├── .gitignore
├── alembic.ini
├── docker-compose.yml
├── pyproject.toml
├── uv.lock
├── AGENTS.md
├── CLAUDE.md
└── README.md
```

The structure may be adjusted during implementation if that improves the architecture and
does not violate the MVP boundaries.

## 6. Data model

Main entity: Research.

### Research

| Field | Type | Description |
|---|---|---|
| id | UUID | Unique identifier |
| title | VARCHAR(255) | Research title |
| task | TEXT | The original task from the user |
| status | VARCHAR(30) | Research status |
| created_at | TIMESTAMPTZ | Creation date |
| updated_at | TIMESTAMPTZ | Update date |

### Statuses

At MVP 0.1:

- created — the research has been created.

The statuses queued, running, completed, and failed will be added in later stages, once AI
task execution exists.

### Constraints

- id is generated on the application side.
- title is required.
- task is required.
- title must not be empty.
- task must not be empty.
- updated_at is refreshed when the record changes.
- All time values are stored in UTC.

Use the standard PostgreSQL UUID type for the UUID.

## 7. REST API

All main endpoints are placed under the prefix:

`/api/v1`

### 7.1 Health check

`GET /health`

Checks that the application is available.

Response:

```json
{
  "status": "ok"
}
```

Additionally, provide an endpoint that checks the database connection:

`GET /health/ready`

Response on a successful check:

```json
{
  "status": "ready",
  "database": "connected"
}
```

If the database is unavailable, the endpoint must return HTTP 503.

The health endpoints must have clearly separated purposes: liveness checks that the
application is running, readiness checks that it is able to accept requests given its
dependencies.

### 7.2 Creating a research

`POST /api/v1/research`

Request:

```json
{
  "title": "History of Prague",
  "task": "Research the history of Prague"
}
```

Response: HTTP 201 Created.

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "title": "History of Prague",
  "task": "Research the history of Prague",
  "status": "created",
  "created_at": "2026-12-08T10:00:00Z",
  "updated_at": "2026-12-08T10:00:00Z"
}
```

### 7.3 Getting the list of research

`GET /api/v1/research`

Support:

- limit — the number of records.
- offset — the offset.

Example:

`GET /api/v1/research?limit=20&offset=0`

Sorting: created_at DESC.

Response:

```json
{
  "items": [],
  "total": 0,
  "limit": 20,
  "offset": 0
}
```

### 7.4 Getting a research

`GET /api/v1/research/{id}`

Returns the full information about the research.

If the record is not found, return HTTP 404.

### 7.5 Deleting a research

`DELETE /api/v1/research/{id}`

If the research is deleted — HTTP 204 No Content.

If the record is not found — HTTP 404.

### 7.6 Error handling

Use standard HTTP codes:

- 200 — successful request.
- 201 — record created.
- 204 — record deleted.
- 400 — malformed request.
- 401 — missing or incorrect API Key.
- 404 — resource not found.
- 422 — validation error.
- 500 — internal server error.
- 503 — service temporarily unavailable.

Errors must be returned in a clear, structured format.

Never return a stack trace or secret data to the client.

## 8. Authorization

At MVP 0.1, implement simple authorization via an API Key.

Requirements:

- The API Key is stored in an environment variable.
- The client sends the key in the `X-API-Key` header.
- An incorrect or missing key results in HTTP 401.
- Secrets are not stored in Git.
- Health endpoints do not require authorization.
- The API Key must not appear in logs.

Authorization may be replaced or extended in the future.

## 9. Working with configuration

Use Pydantic Settings.

Settings must be loaded from environment variables.

Variables:

```env
APP_ENV=development
APP_NAME=AI Researcher
API_V1_PREFIX=/api/v1

DATABASE_URL=

API_KEY=

LOG_LEVEL=INFO
```

The `.env.example` file must contain all required variables without any real secrets.

Real `.env` files must be listed in `.gitignore`.

For connecting to Neon, use a PostgreSQL connection string with SSL.

Never store the connection string in the source code.

## 10. Working with the database

Use:

- Neon PostgreSQL.
- SQLAlchemy 2.x.
- Alembic.
- Psycopg 3.

Requirements:

- Connection via DATABASE_URL.
- Session management through FastAPI dependencies.
- Correct closing of sessions.
- Schema migrations via Alembic.
- No automatic table creation through `create_all()` when starting the production application.

All database schema changes must go through migrations.

For the MVP use synchronous SQLAlchemy + psycopg. Do not add an async database stack
without a real need.

## 11. Testing

Use pytest.

Minimum set of tests:

### Health

- GET /health returns HTTP 200.
- GET /health/ready checks database availability.

### Research

- Creating a research.
- Getting the list.
- Getting an existing research.
- Getting a non-existent research.
- Deleting an existing research.
- Deleting a non-existent research.
- Checking required fields.
- Checking an invalid UUID.
- Checking limit and offset validation.

### Security

- A request without an API Key.
- A request with an incorrect API Key.
- A request with a correct API Key.

Tests must not modify the production Neon database.

Use a separate test database or an isolated test environment.

The test suite runs against a local PostgreSQL container (`docker/compose.test.yml`),
created before the run and discarded after it. Its connection string comes from
`TEST_DATABASE_URL`, and the suite refuses to start without it — so a test run cannot
fall back to the production database. The schema of the test database is built by the same
Alembic migrations as in production, and the tables are truncated between tests.

## 12. Docker and local development

Use a hybrid approach.

### Local development

- Python runs directly on the machine.
- Dependencies are installed through uv.
- FastAPI is started through `uv run fastapi dev`.
- The development database lives in Neon.
- The test database is a separate local PostgreSQL container, started on demand.
- Docker is used for infrastructure when needed.

### Production

- FastAPI runs in a Docker container.
- Neon is used as the external database.
- Docker Compose manages the application and any required infrastructure.
- PostgreSQL is not run in Docker.

The Dockerfile must provide a reproducible build of the application.

The application container must:
- Use pinned dependencies.
- Run as a non-privileged user.
- Receive its settings through environment variables.
- Contain no secrets.
- Handle shutdown correctly.

## 13. Deployment

Target environment: a VPS.

Provide for:

- Docker Engine.
- Docker Compose.
- A FastAPI container.
- A reverse proxy (Nginx or an existing server-side reverse proxy).
- HTTPS.
- A connection to Neon PostgreSQL.
- API Key configuration.
- Logging.
- Container restart on failure.

Example public address:

`https://research-api.example.com`

Swagger:

`https://research-api.example.com/docs`

The production API must be reachable over HTTPS only.

Pass real secrets through protected environment variables on the server.

## 14. CI

Set up GitHub Actions.

On push and pull request:

1. Install Python.
2. Install uv.
3. Install dependencies from the lockfile.
4. Run the code checks.
5. Run pytest.

Use Ruff for style and error checks.

Automated production deployment is optional at this stage. A stable build and testing are
enough for now.

## 15. Documentation

README.md must contain:

- A description of the project.
- Environment requirements.
- Installing Python and uv.
- Configuring `.env`.
- Connecting to Neon.
- Installing dependencies.
- Running the local server.
- Running the tests.
- Running the migrations.
- Docker build/run.
- Deployment instructions.

Swagger must be generated automatically by FastAPI from the endpoints and the Pydantic
schemas.

## 16. Acceptance criteria

MVP 0.1 is considered complete if:

1. The project installs correctly through uv.
2. The application starts locally on Windows and Linux.
3. FastAPI is available locally.
4. Swagger works.
5. Neon PostgreSQL is connected.
6. Alembic runs migrations.
7. CRUD for Research works.
8. Request validation works.
9. The API Key protects the main endpoints.
10. The automated tests pass.
11. The Docker image builds successfully.
12. The service is deployed to a VPS.
13. The API is reachable over HTTPS.
14. The README contains instructions for local startup and deployment.

## 17. Result of MVP 0.1

After the stage is complete we will have a standalone AI Researcher backend service.

It will not yet perform research with AI, but it will be able to:

- Accept research tasks.
- Store them in PostgreSQL.
- Return a list of research.
- Retrieve individual research.
- Delete research.
- Provide an API to external applications.

The architecture will be ready for the next stage — LLM integration in MVP 0.2.

**Next stage: MVP 0.2 — First AI.**
