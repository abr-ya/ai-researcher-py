# Proposal

## Why

The verified image publisher and guarded digest deploy path are complete, but production still runs the source-built image. A first controlled release is needed to prove the normal production path and capture real build-to-service measurements before GitHub receives any deployment credential.

## What Changes

- Select the image published for a successful, exact `master` commit after `ops-009`, and verify its SHA, digest, labels, architecture and CI linkage.
- Perform one operator-driven production release by immutable digest with the existing `ops/deploy.sh`; confirm the container and external HTTPS API are healthy and match the selected image.
- Record the first live VPS pull time, cached/downloaded status, build and publication times, service verification time, old image identity, schema compatibility and available recovery state.
- Update the deployment runbook with the observed cutover and measurement baseline.

This change is limited to the successful release path. An intentional production rollback drill, GitHub SSH credentials, an automatic deploy trigger, manual GitHub dispatch, and the extended failure matrix are out of scope. The existing conditional rollback behavior and safe failure rules remain in force if the release actually fails.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `production-deployment`: production transitions from the source-built container to a verified GHCR image selected by immutable digest, with the live service identity and external availability confirmed after cutover.

## Impact

Affected layers: `deploy` and `docs`. The production VPS, its Compose application service, GHCR image and deployment runbook are involved. The REST API, Neon schema, CI workflow and application secrets do not change unless a migration is found in the candidate; any such migration requires the existing dev-first compatibility gate before release.
