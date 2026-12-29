# Design

## Context

`feature-030` and `feature-037` complete the bounded model-selected question path with local live/degraded evidence; `feature-031`/`feature-032` provide the protected browser and demo gateway, and `ops-026` completes expanded offline gateway QA. The former `feature-033-math-tutor-demo-release` mixed MT01-20 product acceptance with production release, rollback and closure. The owner approved splitting those outcomes: `feature-033-math-tutor-acceptance` owns `MATH-009`; future `feature-038-math-tutor-demo-release` owns `MATH-010`.

## Goals / Non-Goals

**Goals:** Produce one authoritative, redacted MT01–19 acceptance record and explicit MT20 handoff for Math Tutor v0.1; prove the existing local/CI regression gates and closed HTTPS demo path; verify the live model-selected tool and degraded path within an approved budget; document integration guidance and v0.1 limitations.

**Non-Goals:** Production release or continued enablement, production rollback/restore drills, select-release live acceptance (`ops-022`), deferred post-release log/aggregate QA (`ops-025`), new behavior/routes/settings/migrations, shared session storage, or changes to Research/Movie contracts.

## Decisions

### D1. Acceptance ledger as the single source of truth

Create a redacted MT01-20 ledger under this change's `tasks.md` Verification section (and keep product progress references concise). Every row records PASS/FAIL/NOT_RUN, base SHA, environment, command/manual step, expected and actual result, and redacted evidence. Existing archived evidence can be cited only when the underlying command/result and SHA are still applicable; new runs are required for the closed HTTPS/live-hosted checks and current regression baseline. `feature-033` owns MT01-19 and records MT20 as `NOT_RUN` with no PASS claim; by owner decision on 2026-12-29, MT20 live selective-release/rollback evidence is explicitly transferred to `ops-022` and remains a hard gate for `feature-038`/`MATH-010`. No mandatory FAIL or hidden NOT_RUN may remain in `feature-033` scope.

### D2. Regression gates use disposable infrastructure

Run Ruff, full pytest against disposable PostgreSQL (locally when Docker is available, otherwise via the same required CI job), OpenAPI and health checks, Research/Movie regression and deterministic Math matrix checks. CI remains secret-free and uses fakes only. Record exact commands, counts and commit SHA; no production Neon data is modified.

### D3. Closed HTTPS acceptance uses an authorized temporary pilot configuration

Record the VPS baseline first: running API digest/revision, served demo manifest SHA, `/health/ready`, active tester statuses and configured-presence checks without printing `.env` or secrets. After explicit owner authorization for VPS and paid-provider actions, use the documented locked configuration-only procedure with a mode-600 `.env` backup to set `MATH_TUTOR_ENABLED=true` and the exact public HTTPS `MATH_TUTOR_DEMO_ALLOWED_ORIGIN` (no path or trailing slash), confirm provider settings/connectivity and the one-worker/one-replica topology, and recreate only `api` on the recorded digest. After acceptance, restore the disabled state and verify the fixed `404` unless the owner separately approves continued pilot use. This is acceptance evidence, not the controlled release owned by `feature-038`.

### D4. Browser, security and privacy acceptance is closed and redacted

Use at least two active temporary testers for closed HTTPS browser acceptance: sign-in, create, wrong/equivalent step, two hints, real question, solved/new exercise and recovery; verify ownership/audience isolation, suspended/revoked/expired refusals, exact Origin rejection, no API key in browser assets and `Cache-Control: no-store` where required. Inspect only redacted logs/metrics and assets for root, raw question/prompt/completion, PII, secrets, cookies and tokens. Record counts, statuses, durations and usage (`null` cost when unknown), never private content.

### D5. One bounded live model smoke plus degraded proof

Run one real question on the accepted path that demonstrates a model-selected `analyze_equation` call and reviewed intent, within the owner-approved provider spend ceiling, and one degraded case (timeout, malformed output or disabled provider) proving safe `fallback`/`degraded=true` while deterministic steps/hints still work. Never run live provider checks in CI; do not retry outside the approved budget.

### D6. Release prerequisites stay separate

`ops-022` selective-release live acceptance and `ops-025` deferred rollback/log QA are not absorbed into this change. By owner decision on 2026-12-29, the MT20 live selective-release/rollback/restore evidence is transferred to `ops-022`; `feature-033` records MT20 as `NOT_RUN` and never claims PASS. `feature-038-math-tutor-demo-release` owns production rollout, API digest/demo SHA pair, rollback evidence, final remote smoke and archive/closure only after `MATH-009` acceptance, `ops-022` (including MT20 evidence) and `ops-025`.

### D7. Defect handling

A failing acceptance check is documented, not weakened. A behavior/contract change found during acceptance is handled through an explicit fix/change decision rather than hidden inside the ledger; if the owner expands this change to fix it, add the required spec delta and re-run all affected checks.

## Risks / Trade-offs

- **Local Docker may be unavailable** -> Use the required disposable-PostgreSQL CI run and record the exact CI job/SHA rather than substituting production Neon or SQLite.
- **VPS pilot activation changes live configuration** -> Require explicit owner authorization, back up `.env` with mode 600, use the locked configuration-only recreate, verify readiness/health and restore the disabled state after the exercise.
- **Model output varies between runs** -> Record actual redacted counts/outcome for the approved run; a failed live gate blocks completion instead of being replaced with fabricated evidence.
- **Provider billing may be approximate** -> Enforce the agreed ceiling and record reported usage and `null` cost when a verified tariff is unavailable.
- **Stale evidence after later commits** -> Include the exact SHA and rerun affected checks when code, configuration or the deployed pair changes before release.
- **External prerequisites stay separate** -> Record MT20 as `NOT_RUN` and transfer its live evidence to `ops-022`; keep `ops-022`/`ops-025` visible as release blockers and do not mark MT20 or the release ready from local QA alone.

## Migration Plan

No database or application migration is planned. Add/update planning artifacts, acceptance evidence and Math Tutor documentation; perform only the authorized temporary VPS pilot configuration with a recorded backup and restore path. `feature-033` closes with MT20 explicitly transferred to `ops-022`; `feature-038` remains Proposed until `ops-022` (including MT20 evidence) and the remaining release prerequisites are satisfied.
