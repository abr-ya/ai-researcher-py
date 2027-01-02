# AI Researcher — Project Roadmap

This document describes the project as a whole and the order of its platform and product
work. The [Researcher stage roadmap](capabilities/researcher/roadmap.md) owns detailed
MVP 0.1–0.5 scope, and [MVP_0.1.md](MVP_0.1.md) specifies the completed first stage.
The workflow for working with changes is in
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
| Product Track | CAP-001 Movie Research v0.1 (cost and M6 remain); Math Tutor v0.1 release pending; Math Tutor v0.2 learner UX in progress | Complete the independent product acceptance and release gates and local learner UX. | Follow-up Math Tutor v0.2 hosted release after v0.1 closure; Movie hosted UI and English Tutor follow their own gates. |

The tracks have independent version numbers. CAP-001 need not wait for all of
Platform MVP 0.3. Title search at `POST /api/v1/movie-research` and grounded Q&A at
`POST /api/v1/movie-research/query` are specified, implemented and verified over production
HTTPS; Q&A currently returns `answer`, `sources`, `trace`, and `usage`. Cost and
M6 final acceptance remain. The passed live gates are recorded in
[`manual-009` and `manual-010`](manual-testing-backlog.md).
The [v0.1 backlog](capabilities/movie-research/cap-001-movie-research-v0.1-backlog.md) owns the API
product's scope and tests. The proposed [v0.2 backlog](capabilities/movie-research/cap-001-movie-research-v0.2-ui-backlog.md)
owns a separate browser demo and protected gateway. Local React development against the
current Q&A contract may proceed while M5–M6 continue; hosting the UI and inviting testers
remain gated on v0.1 acceptance and the reviewed gateway/security checks. This does not add
a frontend to the API service or change the v0.1 definition of done.
The [Movie Research vision](capabilities/movie-research/product-vision.md) summarizes its user value.

The [Math Tutor technical UI sprint](capabilities/math-tutor/technical-ui-sprint.md)
has established the React/Vite shell, invited-tester access, protected gateway, fixed
model smoke and hosted acceptance. This verifies the delivery path, not the tutoring
product. The deterministic Math Tutor engine is implemented and archived in
`feature-028`; the direct-session API is implemented and archived in `feature-029`.
Its [vision](capabilities/math-tutor/product-vision.md), [scope](capabilities/math-tutor/mvp-0.1.md),
[draft API](capabilities/math-tutor/api-contract.md), [backlog](capabilities/math-tutor/backlog.md),
and [development todo](capabilities/math-tutor/mvp-0.1-todo.md)
record the product gates. The tester-bound demo gateway (`feature-032`), local/dev React
exercise pilot (`feature-031`) and model question intents with live/degraded smoke
(`feature-030`, `feature-037`) are archived. `feature-033` is archived with closed
HTTPS acceptance evidence and integration guidance (MT01–19 PASS); the transferred
MT20 selective rollback/restore check passed in archived `ops-022` on 2027-01-01,
and post-release QA passed in archived `ops-025` on 2027-01-02. Controlled hosted
release/closure (`feature-038`) is the remaining Math Tutor v0.1 task and is In Progress.
The [v0.2 learner UX backlog](capabilities/math-tutor/mvp-0.2-learner-ux-backlog.md)
records local UX work completed in archived `feature-039-math-tutor-learner-ux`: the learner UX is implemented and
offline component/build/asset/viewport checks pass; the owner-approved local-frontend
two-tester flow through the hosted VPS gateway also passed without provider spend or
VPS configuration changes. Publishing v0.2 still waits for v0.1 closure through the
active `feature-038` and a separate follow-up hosted release change.
The earlier fraction and percentage curriculum targets remain deferred without a new version
assignment. Durable progress and Next.js Blog account integration need separate
design decisions.
The first API slice has a 4–5 focused-hour target; it does not include browser
or hosted delivery. English Tutor remains planned after Math Tutor; this priority
does not change CAP-001 v0.1 acceptance.
The [Researcher vision](capabilities/researcher/product-vision.md) summarizes the general
research product behind the platform stages.

The [Researcher stage roadmap](capabilities/researcher/roadmap.md) owns the detailed
MVP 0.1–0.5 scope and target architecture. The cross-product sequence is:

| Stage | Status | Outcome |
|---|---|---|
| MVP 0.1 — First API | Complete | Authorized, persistent Research CRUD API. |
| MVP 0.2 — First AI | Planned; provider adapter exists | Synchronous, persisted first AI response to a Research task. |
| MVP 0.3 — Research Engine | Planned | Search, cross-checking, reports and source citations. |
| MVP 0.4 — Background Research | Planned | Queue, worker, execution status and progress. |
| MVP 0.5 — Research Library | Planned | Run history, versioning and continued research. |

## 4. Development principles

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

## 5. Current status

| Track | Version | Status |
|---|---|---|
| Platform | MVP 0.1 | Done — deployed at `https://31.187.73.201.sslip.io`; see [mvp-0.1-report-2026-12-13.md](mvp-0.1-report-2026-12-13.md) |
| Platform | MVP 0.2 | Current planned stage; no active implementation change |
| Platform | MVP 0.3–0.5 | Planned |
| Product | CAP-001 Movie Research v0.1 | In progress; title search, Q&A, trace and usage are live; cost and M6 remain |
| Product | CAP-001 Movie Research v0.2 UI | Proposed next stage; local client development can start, hosted demo and gateway release follow v0.1 acceptance |
| Product | Math Tutor v0.1 | In progress; engine, API, React pilot and MT01–20 acceptance complete; controlled release pending |
| Product | Math Tutor v0.2 Learner UX / Closed Demo | Local UX complete (`feature-039` archived); UX-008–009 hosted release follows v0.1 closure |
| Product | English Tutor MVP 0.1 | Planned after Math Tutor; detailed scope not yet planned |

Current planning inputs are [MVP_0.2_BACKLOG.md](MVP_0.2_BACKLOG.md) for
the platform and the [CAP-001 v0.1 backlog](capabilities/movie-research/cap-001-movie-research-v0.1-backlog.md)
for the current product. [CAP-001 v0.2](capabilities/movie-research/cap-001-movie-research-v0.2-ui-backlog.md)
is a future product plan. `openspec list` and [the OpenSpec backlog](../openspec/backlog.md)
determine which change, if any, is active.

Additional documents:

- [capabilities/researcher/product-vision.md](capabilities/researcher/product-vision.md) — general Researcher product vision.
- [capabilities/researcher/roadmap.md](capabilities/researcher/roadmap.md) — detailed Researcher MVP 0.1–0.5 stages and target architecture.
- [reports/automatic-deployment-completion-2026-12-19.md](reports/automatic-deployment-completion-2026-12-19.md) — the completed automatic deployment initiative.
- [MVP_0.1.md](MVP_0.1.md) — specification of the completed MVP 0.1 stage.
- [MVP_0.2_BACKLOG.md](MVP_0.2_BACKLOG.md) — the MVP 0.2 stage plan: scope boundaries,
  candidate changes and the decisions still to settle.
- [architecture/architecture-audit-backlog.md](architecture/architecture-audit-backlog.md) — proposed integration audit for the approved Movie Research product.
- [architecture/parallel-development-plan.md](architecture/parallel-development-plan.md) — coordination gates under the current one-change workflow.
- [capabilities/movie-research/cap-001-movie-research-v0.1-backlog.md](capabilities/movie-research/cap-001-movie-research-v0.1-backlog.md) — current Movie Research API product backlog.
- [capabilities/movie-research/product-vision.md](capabilities/movie-research/product-vision.md) — Movie Research product vision.
- [capabilities/movie-research/cap-001-movie-research-v0.2-ui-backlog.md](capabilities/movie-research/cap-001-movie-research-v0.2-ui-backlog.md) — proposed CAP-001 v0.2 browser demo, gateway and API integration backlog.
- [capabilities/math-tutor/backlog.md](capabilities/math-tutor/backlog.md) — proposed Math Tutor v0.1 product slices, dependencies, and acceptance references.
- [capabilities/math-tutor/mvp-0.2-learner-ux-backlog.md](capabilities/math-tutor/mvp-0.2-learner-ux-backlog.md) — proposed learner UX tasks, parallel frontend work and later closed-demo release gate.
- [openspec-workflow.md](openspec-workflow.md) — the workflow for working with changes.
- [../AGENTS.md](../AGENTS.md) — technical memo for agents and developers.
- [../openspec/backlog.md](../openspec/backlog.md) — the queue of work.
