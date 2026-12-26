# Tasks

## 1. Durable interaction and admission budget

- [x] 1.1 Add an additive Alembic revision, model and repository for demo model interactions, including tester foreign key, UTC times, outcome, bounded answer and nullable usage; verify upgrade on the disposable PostgreSQL test database and review that no secret or arbitrary prompt field exists.
- [x] 1.2 Implement atomic per-tester/global lifetime admission, the one-call concurrency bound and stale reservation reconciliation without holding a transaction over provider I/O; verify concurrent PostgreSQL tests admit no more than the caps and refused requests create no row.
- [x] 1.3 Add owner-filtered recent-history and usage aggregation repository methods; verify two-tester isolation, ordering, null usage and empty history with database tests.

## 2. Protected fixed model action

- [x] 2.1 Add disabled-by-default smoke settings and startup/config validation for allowed Origin and effective provider limits; verify config tests cover disabled startup, valid HTTPS or explicit loopback Origin, and invalid enabled settings.
- [x] 2.2 Add demo-only POST/GET schemas and routes using the existing API-key and verified tester-session dependencies, strict empty POST body, exact Origin check, non-cacheable responses and the existing suspended notice; verify route tests cover active, suspended, missing/revoked/expired, disabled, malformed and cross-origin cases.
- [x] 2.3 Implement one server-defined, text-only provider call with finite deadline/output bound, no retry, bounded answer validation and safe result/failure finalization; verify fake-provider tests cover success, absent usage, timeout, invalid output, unavailable configuration, final-write failure, fixed 503 and budget consumption.
- [x] 2.4 Add route-level history, cap and error-envelope coverage, including 429 and 503, and check existing Research, Movie and demo-session regression tests; verify the targeted pytest suite and Ruff pass without live credentials or Neon access.

## 3. Math Tutor technical page

- [x] 3.1 Add a typed client for the protected fixed-question GET/POST endpoints and render the server question, real pending/result/failure, nullable usage, own history and totals while keeping local fixtures labeled as samples; verify client tests cover each state and prevent duplicate submissions.
- [x] 3.2 Handle suspended, revoked and expired access during action/history refresh without retaining another tester's records; verify client session tests and the production build pass.
- [x] 3.3 Update `demo/README.md` with the fixed-smoke UI behavior, disabled state and safe usage display; verify documented local checks match the client commands and no browser bundle contains the upstream API key.

## 4. Controlled activation and hosted acceptance

- [x] 4.1 Document the flag, allowed Origin, hard caps, provider prerequisites, additive migration, operator budget, monitoring and rollback in the deployment runbook; verify the instructions identify every VPS action and its purpose before any live action.
- [ ] 4.2 Prove the migration is rollback-compatible on the Neon development branch with the new and previous API images, then record the evidence required by `ops/deploy.sh`; verify the dev database schema and both image smoke checks without touching production.
- [ ] 4.3 After owner authorization, have the operator perform the guarded API digest deployment with the flag off, configure the production HTTPS Origin and flag on the VPS, then publish the matching demo artifact; verify API readiness, existing endpoints and protected page before a model call, and record digest, SHA and UTC time.
- [ ] 4.4 With two invited testers and an agreed call budget, perform bounded live model actions and inspect redacted records, usage, owner isolation, revocation and quota refusal; verify the TUI-004–006 acceptance matrix and record observed values without secrets or answer text.
- [ ] 4.5 Have the operator exercise the documented demo pointer/API rollback and flag-off recovery, after confirming schema compatibility, and record release-state/selective-deploy readiness with `ops-022`; verify HTTPS behavior and no database downgrade.
- [ ] 4.6 Update `docs/capabilities/math-tutor/technical-ui-sprint.md` evidence and progress only for outcomes actually verified; verify each checked TUI item links to its test or hosted evidence.

## Verification log

- 2026-12-26: Stage 1 (tasks 1.1–1.3): 85 targeted pytest checks passed against disposable local PostgreSQL; `uv run ruff check .` passed. The full suite is reserved for integration task 2.4. No Neon or VPS command was run.
- 2026-12-26: API slice (tasks 2.1–2.3): 86 targeted config/route pytest checks passed against disposable local PostgreSQL and a fake LLM; `uv run ruff check .` passed. Cross-feature regression remains task 2.4. No live provider, Neon or VPS command was run.
- 2026-12-26: Integration task 2.4: 127 targeted demo, Research, Movie and session pytest checks passed; `uv run ruff check .` passed. No live provider, Neon or VPS command was run.
- 2026-12-26: Client tasks 3.1–3.3: 20 Vitest checks, production TypeScript/Vite build and 12 React artifact pytest checks passed; built JS contains no API/LLM key markers. No live provider, Neon or VPS command was run.
- 2026-12-26: Task 4.1: deployment runbook now names the Neon dev compatibility proof, each VPS operator action and its purpose, exact Origin/flags, hard caps, a two-attempt trial budget, aggregate monitoring and flag/demo/API rollback. `git diff --check` and strict OpenSpec validation passed; no Neon or VPS command was run.

## Workflow follow-up

- Archive the change after implementation, review and hosted acceptance satisfy the repository workflow.
- Mark the backlog row Done only after archiving.
