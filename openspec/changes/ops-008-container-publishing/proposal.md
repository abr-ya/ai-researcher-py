# Proposal

## Why

The VPS still builds each release image locally. The agreed automatic release path needs
a verified, reproducible image in GHCR before the server can pull by digest. Measuring the
GitHub build from the first publish will also give the release pipeline a timing baseline.

## What Changes

- Add a separate release workflow that builds only the exact `master` commit whose CI check
  run succeeded; pull requests and failed checks publish nothing.
- Audit the image before public publishing, then publish to public GHCR with the commit SHA,
  OCI provenance labels and an immutable digest output.
- Record image build and publish durations, image size and the selected digest in the release
  run, starting with the first publish and continuing on every subsequent publish.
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
- **External systems:** GitHub Actions and public GHCR. The VPS may pull the image for a
  read-only publication check, but production continues to run the existing image.
