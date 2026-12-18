# Proposal

## Why

Production already runs a verified GHCR image by digest, but an operator must start every release on the VPS. The next step is to let a successful `master` publication trigger that guarded release through a narrowly scoped GitHub credential, while keeping production application secrets on the host.

## What Changes

- Add a dedicated, forced-command SSH entrypoint for GitHub that accepts only an exact verified SHA and project GHCR digest, checks that the SHA is still current on `master`, and invokes the existing guarded release path.
- Configure a `production` GitHub Environment with a dedicated deployment key, verified host key and the minimum connection metadata. Only the deployment job may receive this credential.
- Extend the existing release workflow with a bounded, serialized deployment job after successful publication. It carries the publish job's SHA and immutable digest, reports the release outcome and completed timings, and fails visibly when verification or recovery fails.
- Add contract and disposable integration checks for authorization, identity, stale-release rejection, serialization and failure reporting. Document setup and recovery in the deployment runbook.
- Split the first live automatic release into `ops-012-first-automatic-release` and the longer repeatability and recovery matrix into `ops-013-release-verification`. This keeps all `ops-011` checks executable before its required archive and merge.

Out of scope: the first production release triggered by the merged workflow, intentional production rollback drills, changes to API behavior or database schema, and host-wide SSH or firewall policy changes. The first live release is the opening gate of `ops-012`.

## Capabilities

### New Capabilities

- `automatic-image-deployment`: Eligibility, restricted access, immutable identity, serialization, production verification and reporting for a GitHub-triggered image release.

### Modified Capabilities

None. The existing CI, publishing, manual image-release and production deployment requirements remain in force.

## Impact

Affected layers: `deploy`, `ci`, `docs`. Expected changes include `.github/workflows/release.yml`, a tracked restricted server entrypoint under `ops/`, its tests, the production runbook and GitHub Environment configuration. The VPS gains a dedicated deploy-trigger account and key; its existing application `.env`, Neon database and operator release route remain under the current contracts.
