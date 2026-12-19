# Proposal

## Why

The first automatic production release succeeded, but one successful run does not establish repeatability or show that the guarded recovery paths still work after automation was added. This change closes the release initiative with a second real release comparison and fault checks against disposable infrastructure.

## What Changes

- Verify a later eligible `master` release end to end and compare its build, registry push, VPS pull and CI-created-to-verified-production timings with the `ops-012` baseline. Use an existing later run if its identity and production state can be verified; do not create a production push solely for measurement.
- Run the deferred `manual-008` core gate and the extended release matrix on a non-production Linux Docker host. Cover safe rerun, stale SHA, unavailable pull or SSH, migration and smoke failures, interruption, rollback failure, state reconciliation and image retention; record a result matrix and any remaining limits.
- Close the operations runbook for key rotation, manual release and emergency recovery. Correct a confirmed release-path defect within this scope if a check exposes one, with a matching regression test.

Out of scope: intentional production failure drills, a new deployment interface, API or database-schema changes, and host-wide SSH or firewall policy changes. Any larger defect becomes a separate backlog item.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `automatic-image-deployment`: require durable evidence of repeatability and recovery checks before the automatic release path is considered operationally verified.

## Impact

Affected layers: `deploy`, `ci`, `docs`. Expected work is in `ops/tests/deploy-check.sh`, focused release tests if a defect is found, the deployment runbook and release evidence. Production remains on the existing automatic workflow and guarded digest path; the disposable checks use local Docker and a disposable PostgreSQL instance.
