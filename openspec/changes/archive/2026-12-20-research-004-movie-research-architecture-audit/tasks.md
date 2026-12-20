# Tasks

## 1. Baseline and current architecture

- [x] 1.1 Record branch, full base SHA, date, worktree status, Python/OpenSpec versions, available test tooling, and source documents in docs/architecture/audit.md; verify each recorded command and path against the checkout.
- [x] 1.2 PLAT-001: Trace app factory, routes, dependencies, configuration, service/repository flow, tests, and import direction; verify the report cites exact paths and the existing Research request path.
- [x] 1.3 PLAT-002: Locate the real LLM adapter, provider contract, tool schemas, model tool calling, loop, trace, and usage code; verify each item is marked PRESENT, ABSENT, or UNKNOWN with paths/tests rather than roadmap inference.
- [x] 1.4 PLAT-003: Map models, sessions, migration heads, table ownership, test database, and possible movie persistence needs; verify the report states whether a CAP migration is necessary and why.

## 2. Execution, safety, and compatibility

- [x] 2.1 PLAT-004: Trace blocking I/O, deadlines, cancellation/cleanup, concurrency controls, and worker availability; verify measured claims have commands and unmeasured risks are labeled UNKNOWN.
- [x] 2.2 PLAT-005: Inspect API-key auth, validation, safe errors, settings, logging, and release-secret boundaries for TMDB and LLM integration; verify the report separates CAP blockers from general debt and cites relevant specs.
- [x] 2.3 PLAT-006: Run Ruff and pytest against the isolated disposable PostgreSQL when available, inspect OpenAPI and existing Research/health/error tests, and review the release runbook read-only; verify PASS/FAIL/NOT_RUN evidence at the tested SHA and no production or paid-provider access.

## 3. Product decision and handoff

- [x] 3.1 PLAT-007: Compare actual capabilities with Platform MVP 0.2/0.3 and CAP-001, evaluate reuse versus minimal additions, and state a dependency order; verify every proposed shared change has an owner, a regression check, and a reason it is required.
- [x] 3.2 Write the next ADR with H1 and a proposed H2 decision (GO, GO WITH DEPENDENCIES, or HOLD), including the separate movie route, draft request/response examples, auth, provider/tool boundaries, configuration, and unresolved items; verify the ADR cites report evidence and does not claim the route exists.
- [x] 3.3 Correct docs/architecture/architecture-audit-backlog.md and the coordination plan to place normative movie API spec deltas in the later product change; verify neither document directs archiving an unimplemented endpoint into current specs.
- [x] 3.4 Review the report and ADR against PLAT-001 through PLAT-007, run openspec validate --strict, and record H2 owner review or an explicitly pending decision; verify no application code, current specs, credentials, or deployment artifacts changed.

## Verification

- Tasks 1.1–2.3: evidence recorded at base SHA `82ce393` / tested SHA `083eaf1` in
  `docs/architecture/audit.md` §1–§7 (commands and results inline).
- Task 3.1: comparison, reuse list and dependency order in `audit.md` §8; every
  proposed shared change has an owner, a reason and a regression check.
- Task 3.3: `architecture-audit-backlog.md` (PLAT-007 row, status header) and
  `parallel-development-plan.md` (status header, step 3) now state that normative
  movie API spec deltas belong to the later product change; neither directs
  archiving an unimplemented endpoint into current specs.
- Task 3.4: report and ADR reviewed against PLAT-001…007 (§2–§8 map one-to-one);
  `openspec validate research-004-movie-research-architecture-audit --strict` —
  valid. `git status` shows only `docs/` and change-artifact changes;
  `git diff --stat` over `app/`, `tests/`, `migrations/`, `openspec/specs/`,
  `.github/`, `docker/`, `ops/` is empty — no application code, current specs,
  credentials or deployment artifacts changed.
- **H2 owner review: ACCEPTED.** The owner approved `GO WITH DEPENDENCIES` on
  2026-12-20 (prerequisite: the tool-capable `llm-provider` contract extension as
  its own platform change). All tracked tasks are complete; the change is ready to
  archive per the workflow follow-up below.

## Workflow follow-up

- Seek approval for each documentation commit stage under the repository workflow.
- Archive the research change and mark its backlog row Done only after H2 is accepted and all tracked tasks are complete.
