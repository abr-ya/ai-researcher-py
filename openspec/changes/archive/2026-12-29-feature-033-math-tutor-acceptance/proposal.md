# Proposal

## Why

Math Tutor v0.1 implementation slices (`feature-028`-`feature-032` and `feature-037`) plus the expanded gateway QA (`ops-026`) are complete, but the product has no single, complete MT01-20 acceptance record and the closed HTTPS demo path has not been accepted end to end. Splitting the former hosted-release item separates product acceptance (`MATH-009`) from controlled production release and closure (`MATH-010`) so the acceptance evidence can be assembled and verified without mixing it with release/rollback decisions.

## What Changes

- Promote `feature-033-math-tutor-acceptance` as the acceptance change for Math Tutor v0.1 (`MATH-009`).
- Build and verify one MT01-20 acceptance ledger with PASS/FAIL/NOT_RUN, base/release SHA, environment, command or manual step and redacted evidence.
- Run the required local/CI regression gates: Ruff, full pytest against disposable PostgreSQL, OpenAPI, health, Research/Movie regression and deterministic Math checks.
- With explicit owner authorization, temporarily enable the existing Math Tutor configuration on the VPS through the locked configuration-only procedure and perform the closed HTTPS browser/API smoke, live model-selected `analyze_equation` check, degraded check, security/isolation/privacy checks and operating-limit verification. Restore the disabled state after the acceptance exercise unless the owner separately approves continued pilot use.
- Document concise API integration guidance and v0.1 operating limitations, including the one-worker/one-replica in-memory store constraint, restart/expiry behavior, Origin and credential rules, model degradation, quotas/budget and rollback caveats.
- Record any failing acceptance case and block `MATH-009` completion unless the case passes or is handled by an explicitly approved separate fix; do not weaken an assertion or hide a NOT_RUN. MT20 live selective-release/rollback evidence is explicitly transferred to `ops-022` by owner decision on 2026-12-29: it stays `NOT_RUN` in this ledger with no PASS claim and remains a hard gate for `feature-038`/`MATH-010`, while it does not block `feature-033` closure.

Out of scope: production release approval, final rollout, rollback drills and release closure (`MATH-010`, `feature-038-math-tutor-demo-release`); `ops-022` selective-release live acceptance (including the transferred MT20 rollback/restore evidence) and `ops-025` post-release QA (they remain separate prerequisite changes); new Math Tutor product behavior or API contracts; shared session storage; schema migrations; unbounded provider spend.

## Capabilities

### New Capabilities

None. This is an acceptance, regression and documentation change; `skip_specs: true` records that no behavioral requirement changes.

### Modified Capabilities

None. Existing `math-tutor-*`, demo, deployment and platform specs remain authoritative. If acceptance finds a contract defect, it is recorded and handled through a separate explicit decision/fix rather than silently changing a spec here.

## Impact

- **Layers:** `docs` (acceptance ledger, integration guidance and progress/backlog references), `deploy` (authorized temporary VPS pilot configuration and verification), and existing `research`/`api` code only as read-only targets of regression checks; no planned schema or contract changes.
- **Resources and gates:** VPS `/opt/ai-researcher/.env` and container recreation only after explicit owner approval and with a mode-600 backup; one bounded paid-provider smoke within an owner-approved ceiling; no secrets, raw learner text, prompts, completions, roots, tokens or cookies in evidence.
- **Dependencies:** completed `feature-030`, `feature-031`, `feature-032`, `feature-037` and `ops-026`; MT20 live evidence is owned by `ops-022` and is required before `feature-038`; `feature-038` owns the later controlled release, rollback evidence and closure after this change, `ops-022` (including MT20 evidence) and `ops-025`.
