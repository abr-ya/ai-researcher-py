# Proposal

## Why

`feature-032-math-tutor-demo-gateway` added tester-bound Math Tutor routes under `/api/demo/v1/math-tutor/*` with an independent session token, exact Origin validation, no-store responses and focused local gate checks. That change explicitly deferred the expanded negative, lifecycle, quota and concurrency matrix to `ops-026-math-tutor-demo-gateway-qa` before hosted release `feature-033`. The direct API, demo client and model question path are now merged, so the remaining gateway risk is cross-tester/audience bypass, tester revocation/expiry/suspension edges, Origin/body/limit boundaries and concurrent request behavior.

## What Changes

- Add bounded local QA coverage for the existing `/api/demo/v1/math-tutor/*` behavior using the disposable PostgreSQL test database and offline TestClient/direct-store checks:
  - two-tester read/write isolation;
  - missing or wrong Math session token and direct/demo audience mismatch;
  - missing or wrong API key and tester cookie;
  - revoked, expired, suspended and reactivated testers;
  - absent, blank or foreign Origin on create/message mutations, while GET stays Origin-free;
  - strict invalid bodies, unknown fields and published error mappings;
  - privacy/no-store behavior on success, suspended notices and errors;
  - per-tester, per-session, question-rate and global limits, including expiry slot recovery;
  - concurrent creation and revision/in-flight message races.
- Record dated redacted evidence and commands; if QA finds a defect, record it and fix it separately without weakening the test or contract, then rerun the matrix.
- No new routes, status codes, schemas, database migrations, browser changes, provider calls, production configuration or VPS action are planned. This change opts out of spec deltas with `skip_specs: true`; existing `math-tutor-demo-access` and related specs remain authoritative.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None expected. This is expanded verification of the existing gateway contract; any defect requiring a behavior or spec change is handled as a separate fix and explicit decision.

## Impact

Focused pytest coverage under `tests/` (including the migrated disposable-database path), verification evidence in this change, and minor Math Tutor progress/backlog references. No application behavior, deployment configuration, Neon access, paid provider call or hosted enablement is changed by the QA work itself.
