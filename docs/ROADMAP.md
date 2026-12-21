# AI Researcher — Project Roadmap

This document describes the product as a whole: what it is, what it consists of, and which
stages of development it goes through. The details of the current stage are in
[MVP_0.1.md](MVP_0.1.md), the workflow for working with changes is in
[openspec-workflow.md](openspec-workflow.md), and the technical rules for agents are in
[../AGENTS.md](../AGENTS.md).

## 1. About the project

**AI Researcher** is a standalone AI service that runs research on topics given by the user.

The service exposes a REST API through which external applications can create research
tasks, receive results, review sources, and continue previously started research.

The central idea is to build a universal Research Agent that is independent of any
specific interface, AI model, or search provider. Product capabilities use that
platform to solve focused user problems. Platform and product versions have
independent numbering and acceptance criteria.

### Core principles

- API-first: interaction with the service happens through the REST API.
- Client independence: the API service contains no frontend of its own; optional product clients are separately built and deployed.
- AI-provider independence: the LLM can be swapped without rewriting the business logic.
- Result persistence: research and its results are stored in PostgreSQL.
- Gradual development: each version extends the previous one.
- The API must be independently deployable and usable after every stage.

## 2. Technology stack

| Component | Technology |
|---|---|
| Language | Python |
| Backend | FastAPI |
| Package manager | uv |
| Data validation | Pydantic |
| ORM | SQLAlchemy |
| Database migrations | Alembic |
| Database | Neon PostgreSQL |
| AI Provider | polza.ai gateway via OpenAI SDK; primary model `deepseek/deepseek-v4.1-flash-1214` (ADR 0001) |
| Search Provider | To be chosen at MVP 0.3 |
| Background tasks | Redis + Worker |
| Agent orchestration | Own logic, LangGraph later |
| Containerization | Docker |
| Deployment | VPS |
| CI/CD | GitHub Actions |

## 3. Development tracks

| Track | Current stage | Goal | Next stage |
|---|---|---|---|
| Platform Track | MVP 0.2 — First AI (planned; no active change yet) | Develop reusable Research and service capabilities. | MVP 0.3 — Research Engine. |
| Product Track | CAP-001 Movie Research v0.1 (M5–M6 remain) | Complete observable trace, usage, cost and final acceptance for the already live Movie Q&A API. | CAP-001 Movie Research v0.2 UI (local development may proceed), then English Tutor MVP 0.1. |

The tracks have independent version numbers. CAP-001 need not wait for all of
Platform MVP 0.3. Title search at `POST /api/v1/movie-research` and grounded Q&A at
`POST /api/v1/movie-research/query` are specified, implemented and verified over production
HTTPS; the Q&A response currently contains `answer` and `sources`. M5 trace, usage and cost
and M6 final acceptance remain. The passed live gates are recorded in
[`manual-009` and `manual-010`](manual-testing-backlog.md).
The [v0.1 backlog](capabilities/cap-001-movie-research-v0.1-backlog.md) owns the API
product's scope and tests. The proposed [v0.2 backlog](capabilities/cap-001-movie-research-v0.2-ui-backlog.md)
owns a separate browser demo and protected gateway. Local React development against the
current Q&A contract may proceed while M5–M6 continue; hosting the UI and inviting testers
remain gated on v0.1 acceptance and the reviewed gateway/security checks. This does not add
a frontend to the API service or change the v0.1 definition of done.

The Platform Track stages are described below.

### MVP 0.1 — First API

**Goal:** create a working backend service with a REST API and persistent data storage.

Detailed specification of the stage: [MVP_0.1.md](MVP_0.1.md). Decomposition of MVP 0.1
into individual changes: [../openspec/backlog.md](../openspec/backlog.md) (`feature-001` …
`feature-009`, `ops-001`).

Functionality:

- Initialize the Python project.
- Set up FastAPI.
- Versioned REST API under `/api/v1`.
- Connect to Neon PostgreSQL.
- SQLAlchemy.
- Alembic.
- Pydantic schemas.
- CRUD for research.
- Swagger/OpenAPI.
- Health check.
- Basic automated tests.
- Dockerfile for the application.
- Deployment to a VPS with HTTPS.
- Basic API protection.

Main entity: Research.

Result:

A working, publicly available API through which research can be created, retrieved,
reviewed, and deleted.

Readiness criteria:

- The API is reachable over the internet.
- Swagger works.
- Data is stored in Neon PostgreSQL.
- CRUD operations work.
- Migrations run.
- Tests pass.
- The API is protected against unauthorized access.

### MVP 0.2 — First AI

**Goal:** integrate a language model and teach the service to perform AI analysis of user
tasks.

Decomposition of MVP 0.2 into candidate changes: [MVP_0.2_BACKLOG.md](MVP_0.2_BACKLOG.md).

Functionality:

- LLM API integration.
- Initial DeepSeek support.
- AI provider abstraction.
- Configuration through environment variables.
- System prompts.
- Triggering AI analysis of a research task.
- Persisting results in PostgreSQL.
- Error handling and timeouts.
- Markdown response format (the run result is stored and returned as-is).

New API:

- `POST /api/v1/research/{id}/run`

At this stage execution happens synchronously within the HTTP request. Background tasks are
not implemented yet.

Result:

The user submits a task through the API and receives a persisted language-model response.

### MVP 0.3 — Research Engine

**Goal:** turn the AI responder into a real Research Agent that gathers information on
its own.

Functionality:

- Search API integration.
- Research planning.
- Search query generation.
- Information search on the internet.
- Fetching web page content.
- Extracting text and metadata.
- Analysis of multiple sources.
- Cross-referencing information.
- Report generation.
- Persisting sources.
- Source citations in the final report.
- Structured response format (JSON) — moved from MVP 0.2.

Workflow:

1. Planning.
2. Searching.
3. Fetching.
4. Analysis.
5. Reporting.

Result:

The agent receives a topic, gathers information on its own, analyzes the material, and
produces a report with sources.

### MVP 0.4 — Background Research

**Goal:** make long-running research execute independently of HTTP requests.

Functionality:

- Redis.
- Background task queue.
- Separate Worker.
- Asynchronous research execution.
- Execution statuses.
- Progress reporting.
- Error handling.
- Task retry.
- Polling API for status checks.

Main statuses:

- created
- queued
- running
- completed
- failed

Result:

The API accepts research tasks quickly, while their execution happens in the background.

### MVP 0.5 — Research Library

**Goal:** build a full research library that allows continuing and updating previously
completed work.

Functionality:

- Research library.
- Sources stored separately from reports.
- Run history.
- Report versioning.
- Notes and conclusions.
- Continuing existing research.
- Extending old reports.
- Refreshing outdated information.
- Preserving the context of previous work.

Possible future development:

- LangGraph for managing complex scenarios.
- RAG for working with accumulated material.
- Semantic search.
- Scheduled research.

Result:

A full Research Agent backed by a persistent library of knowledge.

## 4. Target architecture

By MVP 0.5 the architecture is expected to be:

- FastAPI — the external REST API.
- Application Services — business logic.
- Agent Layer — the research execution logic.
- Provider Integrations — AI and search providers.
- PostgreSQL — persistent data storage.
- Redis — background task queue.
- Worker — execution of long-running operations.

External clients:

- Next.js applications.
- NestJS applications.
- CLI.
- Other external services.

All clients interact with the Research Agent through the REST API.

## 5. Development principles

1. Develop in small iterations.
2. Every version must remain operational.
3. Do not add functionality from later stages prematurely.
4. Write automated tests.
5. Use OpenSpec to manage changes.
6. Update the documentation together with the implementation.
7. Do not couple business logic to a specific AI provider.
8. Do not store secrets in the repository.
9. Support Windows 11 and Linux.
10. Use Docker for deployment and infrastructure without complicating local development.

## 6. Current status

| Track | Version | Status |
|---|---|---|
| Platform | MVP 0.1 | Done — deployed at `https://31.187.73.201.sslip.io`; see [mvp-0.1-report-2026-12-13.md](mvp-0.1-report-2026-12-13.md) |
| Platform | MVP 0.2 | Current planned stage; no active implementation change |
| Platform | MVP 0.3–0.5 | Planned |
| Product | CAP-001 Movie Research v0.1 | In progress; title search and Q&A are live and verified, M5–M6 remain |
| Product | CAP-001 Movie Research v0.2 UI | Proposed next stage; local client development can start, hosted demo and gateway release follow v0.1 acceptance |
| Product | English Tutor MVP 0.1 | Next product; detailed scope not yet planned |

Current planning inputs are [MVP_0.2_BACKLOG.md](MVP_0.2_BACKLOG.md) for
the platform and the [CAP-001 v0.1 backlog](capabilities/cap-001-movie-research-v0.1-backlog.md)
for the current product. [CAP-001 v0.2](capabilities/cap-001-movie-research-v0.2-ui-backlog.md)
is a future product plan. `openspec list` and [the OpenSpec backlog](../openspec/backlog.md)
determine which change, if any, is active.

Additional documents:

- [reports/automatic-deployment-completion-2026-12-19.md](reports/automatic-deployment-completion-2026-12-19.md) — the completed automatic deployment initiative.
- [MVP_0.1.md](MVP_0.1.md) — specification of the completed MVP 0.1 stage.
- [MVP_0.2_BACKLOG.md](MVP_0.2_BACKLOG.md) — the MVP 0.2 stage plan: scope boundaries,
  candidate changes and the decisions still to settle.
- [architecture/architecture-audit-backlog.md](architecture/architecture-audit-backlog.md) — proposed integration audit for the approved Movie Research product.
- [architecture/parallel-development-plan.md](architecture/parallel-development-plan.md) — coordination gates under the current one-change workflow.
- [capabilities/cap-001-movie-research-v0.1-backlog.md](capabilities/cap-001-movie-research-v0.1-backlog.md) — current Movie Research API product backlog.
- [capabilities/cap-001-movie-research-v0.2-ui-backlog.md](capabilities/cap-001-movie-research-v0.2-ui-backlog.md) — proposed CAP-001 v0.2 browser demo, gateway and API integration backlog.
- [openspec-workflow.md](openspec-workflow.md) — the workflow for working with changes.
- [../AGENTS.md](../AGENTS.md) — technical memo for agents and developers.
- [../openspec/backlog.md](../openspec/backlog.md) — the queue of work.
