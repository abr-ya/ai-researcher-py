# Tasks

## 1. Baseline and current architecture

- [ ] 1.1 Record branch, full base SHA, date, worktree status, Python/OpenSpec versions, available test tooling, and source documents in docs/architecture/audit.md; verify each recorded command and path against the checkout.
- [ ] 1.2 PLAT-001: Trace app factory, routes, dependencies, configuration, service/repository flow, tests, and import direction; verify the report cites exact paths and the existing Research request path.
- [ ] 1.3 PLAT-002: Locate the real LLM adapter, provider contract, tool schemas, model tool calling, loop, trace, and usage code; verify each item is marked PRESENT, ABSENT, or UNKNOWN with paths/tests rather than roadmap inference.
- [ ] 1.4 PLAT-003: Map models, sessions, migration heads, table ownership, test database, and possible movie persistence needs; verify the report states whether a CAP migration is necessary and why.

## 2. Execution, safety, and compatibility

- [ ] 2.1 PLAT-004: Trace blocking I/O, deadlines, cancellation/cleanup, concurrency controls, and worker availability; verify measured claims have commands and unmeasured risks are labeled UNKNOWN.
- [ ] 2.2 PLAT-005: Inspect API-key auth, validation, safe errors, settings, logging, and release-secret boundaries for TMDB and LLM integration; verify the report separates CAP blockers from general debt and cites relevant specs.
- [ ] 2.3 PLAT-006: Run Ruff and pytest against the isolated disposable PostgreSQL when available, inspect OpenAPI and existing Research/health/error tests, and review the release runbook read-only; verify PASS/FAIL/NOT_RUN evidence at the tested SHA and no production or paid-provider access.

## 3. Product decision and handoff

- [ ] 3.1 PLAT-007: Compare actual capabilities with Platform MVP 0.2/0.3 and CAP-001, evaluate reuse versus minimal additions, and state a dependency order; verify every proposed shared change has an owner, a regression check, and a reason it is required.
- [ ] 3.2 Write the next ADR with H1 and a proposed H2 decision (GO, GO WITH DEPENDENCIES, or HOLD), including the separate movie route, draft request/response examples, auth, provider/tool boundaries, configuration, and unresolved items; verify the ADR cites report evidence and does not claim the route exists.
- [ ] 3.3 Correct docs/architecture/architecture-audit-backlog.md and the coordination plan to place normative movie API spec deltas in the later product change; verify neither document directs archiving an unimplemented endpoint into current specs.
- [ ] 3.4 Review the report and ADR against PLAT-001 through PLAT-007, run openspec validate --strict, and record H2 owner review or an explicitly pending decision; verify no application code, current specs, credentials, or deployment artifacts changed.

## Workflow follow-up

- Seek approval for each documentation commit stage under the repository workflow.
- Archive the research change and mark its backlog row Done only after H2 is accepted and all tracked tasks are complete.
