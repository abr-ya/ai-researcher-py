# Architecture Audit for CAP-001 Movie Research: Backlog

**Status:** Executed as `research-004-movie-research-architecture-audit` (2026-12-20).
The evidence is [audit.md](audit.md) and the decision is
[ADR 0002](../adr/0002-movie-research-integration.md). This document is the original
tasking, retained for reference; where it and the report differ, the report wins.

**Prepared:** 2026-12-19

## Purpose and sources

Assess how the approved first Product Track MVP, Movie Research v0.1, could fit the existing FastAPI service without changing the published Research API or disrupting the [Platform MVP 0.2 plan](../MVP_0.2_BACKLOG.md). Record the actual architecture, specific gaps, integration options, and evidence in an audit report and an ADR. This document proposes the audit; it does not report findings or select a technical design.

Repository sources: [architecture and change rules](../../AGENTS.md), [product roadmap](../ROADMAP.md), [current OpenSpec specifications](../../openspec/specs/), [OpenSpec backlog](../../openspec/backlog.md), [API contract](../api-contract.md), [deployment completion report](../reports/automatic-deployment-completion-2026-12-19.md), and the [Movie Research proposal](../capabilities/movie-research/cap-001-movie-research-v0.1-backlog.md). Verify each source again at the audit base SHA. No local copy of the external “AI Platform v0.3” or original CAP specification is available; their detailed technical claims are not treated as accepted contracts.

As of this plan, MVP 0.1 is complete and MVP 0.2 is planned. The [provider evaluation](../research/llm-provider-evaluation.md) is complete, but that does not mean an LLM adapter or tool loop is implemented. No OpenSpec change is active. [The roadmap](../ROADMAP.md) approves Movie Research as the first Product Track MVP and English Tutor as the next product. CAP-001 does not require full Platform MVP 0.3 completion, but its specific dependencies must be identified.

## Execution rules

1. If this audit is promoted, give it the next unused `research-NNN-kebab-name` backlog ID and matching change directory and branch (the MVP 0.2 plan already uses `research-003`), following the [OpenSpec workflow](../openspec-workflow.md). `PLAT-001` through `PLAT-007` are task labels within that change, not separate change IDs. Keep at most one active change.
2. Record the base branch, full SHA, date, worktree status, Python/OpenSpec versions, and environmental limits. Use paths and line numbers at that SHA, commands with results, or clearly labeled document references as evidence.
3. Keep the audit read-only for application code. It may add its report, ADR, and OpenSpec artifacts after promotion. Do not edit API, database, infrastructure, tests, or runtime dependencies as part of the audit.
4. Run Ruff and pytest only with the project's isolated test setup. Do not use production credentials or paid/live providers for an audit. Mark unavailable checks `NOT_RUN` with a reason; mark unverified claims `UNKNOWN`.
5. An early handoff (H1) may identify safe boundaries. The final handoff (H2) must validate the chosen `POST /api/v1/movie-research` integration and state its schema, dependency, and ownership decisions. Neither handoff authorizes implementation by itself; see the [coordination plan](parallel-development-plan.md).

## Audit tasks

| ID | Inspection and evidence | Output |
|---|---|---|
| PLAT-001 | Map app factory, routes, dependencies, configuration, service/repository boundaries, tests, and import direction. Trace the existing Research request. | As-is map and candidate extension points. |
| PLAT-002 | Locate actual provider adapters, tool schemas, model tool calling, loop, trace, and usage code. Mark each `PRESENT`, `ABSENT`, or `UNKNOWN`; do not infer implementation from the roadmap. | Reuse/gap matrix with exact paths and tests. |
| PLAT-003 | Map SQLAlchemy models, sessions, migration heads, table ownership, and the isolated test database. Check whether the candidate capability needs persistence. | Data and migration decision; compatibility risks if a migration is proposed. |
| PLAT-004 | Trace blocking I/O, request deadlines, cleanup, concurrency limits, and worker availability. Respect the synchronous database architecture and MVP stage boundaries. | Execution map and measured or explicitly unmeasured risks. |
| PLAT-005 | Inspect API-key authorization, validation, error redaction, configuration, request logging, and release-secret boundaries. Identify what a new external data provider would require. | Security and operating risks, with CAP blockers separated from general debt. |
| PLAT-006 | Record current Research/health/OpenAPI behavior and CI/test baseline. Review release verification and rollback limits using the existing runbook and report; do not perform a production drill. | Compatibility baseline with `PASS`/`FAIL`/`NOT_RUN` evidence. |
| PLAT-007 | Compare CAP-001 scope with actual capabilities and stage plans. Evaluate reuse, minimal compatible additions, and deferral. Record the selected movie route and draft request/response examples in the ADR. | ADR, dependency order, owners, and H2 `GO` / `GO WITH DEPENDENCIES` / `HOLD` decision. The **normative** movie API spec delta belongs to the later CAP-001 product change — never to this audit, whose archive must not advertise an unimplemented endpoint as current behavior. |

The audit should test the existing `app/api/v1`, `app/core`, `app/models`, `app/schemas`, `app/repositories`, and `app/services` layout against [AGENTS.md](../../AGENTS.md). A proposed `app/modules/` tree or “shared AI core” is an option to evaluate, not an accepted replacement for the current layout. Redis, a broker, a new ORM stack, and a general agent framework need separate justification and stage decisions.

## Acceptance and deliverables

- [ ] Each task records evidence at the base SHA, known gaps, and a clear result or `NOT_RUN`.
- [ ] The audit distinguishes existing behavior, planned Platform MVP 0.2/0.3 behavior, and the approved CAP-001 direction with its still-open technical contracts.
- [ ] The ADR validates `POST /api/v1/movie-research` and its request/response contract, or explicitly blocks integration until an OpenSpec decision. The current `POST /api/v1/research` body is `{title, task}` and must not silently change.
- [ ] Every required shared change has an owner, a proposed backlog/OpenSpec item, a regression check, and a dependency order. Do not create speculative changes for hypothetical needs.
- [ ] The report separates CAP-specific blockers from existing deployment debt and cites the [deployment runbook](../ci-cd/deployment.md) for release operations.
- [ ] Any promoted audit change is validated and archived through the repository workflow after review.

Suggested artifacts after promotion: `docs/architecture/audit.md` for evidence, an ADR under [docs/adr](../adr/) using its next available number, and `tasks.md` in the matching OpenSpec change. The report header should record date, base SHA, scope, environment, test results, and H2 status. Do not create those files or mark these tasks done merely because this plan exists.
