# Proposal

## Why

The selective release mechanism is implemented, but the live rollback and restore evidence transferred from Math Tutor MT20 is still missing. A bounded live drill is the remaining operational gate before `feature-038` can close Math Tutor MVP 0.1.

## What Changes

- Exercise the restricted demo rollback channel by restoring the previously published demo SHA, and verify the served manifest and page.
- Verify the API container digest remains unchanged and `/health/ready` remains ready throughout the demo rollback and restore.
- Restore the currently published demo SHA and verify its manifest and page again.
- Record redacted SHA, environment, commands, expected and actual results, and MT20 PASS evidence.
- Keep failure/recovery drills, frontend-only and docs-only release evidence, staging cleanup, retention evidence, and operational-readiness sign-off in `ops-028`.

Out of scope: API deployment or rollback, database changes, feature changes, hosted Math Tutor rollout or enablement, broad selective-release matrix testing, and changes to published system behavior.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. This change records live acceptance evidence for behavior already specified and implemented; it does not change system requirements.

## Impact

Affected layers: deploy, docs. The change uses the existing `react-production` GitHub workflow, restricted VPS rollback channel, HTTPS demo endpoints, API health endpoint, and Math Tutor acceptance ledger. No application code, API contract, database schema, or provider behavior changes are planned.
