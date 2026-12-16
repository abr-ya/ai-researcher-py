# Proposal

## Why

The VPS still builds each release image locally. The agreed automatic release path needs
a verified, reproducible image in GHCR before the server can pull by digest. The workflow
must measure the GitHub build from its first publish so the next change can record a baseline.

## What Changes

- Add a separate release workflow that builds only the exact `master` commit whose CI check
  run succeeded; pull requests and failed checks publish nothing.
- Audit the local image and add a guarded GHCR publisher with the commit SHA, OCI source and
  revision labels, and an immutable digest output. The first live publish, visibility check
  and digest pull are the entry gate of `ops-009` after this workflow reaches `master`.
- Instrument build and publication durations, image size and the selected digest in every
  release run; `ops-009` verifies and records the first actual values.
- Update the long-lived auto-deploy plan so later changes record VPS pull duration and the
  elapsed time from a `master` push to successful production smoke verification.

### Out of scope

- No production deployment, VPS configuration, SSH credential, migration or rollback change.
  Those belong to `ops-009` through `ops-011`.
- No separate monitoring service or periodic synthetic deployment. Timing is collected on
  each real release; alert thresholds can be chosen after a baseline exists.

## Capabilities

### New Capabilities

- `container-publishing`: verified commit images are published to GHCR with an immutable
  identity and observable build timing.

### Modified Capabilities

None. The existing `continuous-integration` gate remains in force.

## Impact

- **Layers:** ci, deploy, docs.
- **Files:** `.github/workflows/release.yml`, workflow contract tests, and
  `docs/ci-cd/auto-deploy-backlog.md` / `docs/ci-cd/auto-deploy-roadmap.md`.
- **External systems:** GitHub Actions and GHCR once merged. The first GHCR and read-only
  VPS pull checks are handed to `ops-009`; production continues to run the existing image.
