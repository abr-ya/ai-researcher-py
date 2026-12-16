# Proposal

## Why

The verified image publisher is on `master`, but production still builds from source on
the 1 GB VPS. The first GHCR image must be checked and a digest-pinned manual release
path prepared and verified before later automation can activate it.

## What Changes

- Verify the first GHCR run for merge SHA `c6e9de90b8406454c1721e12246b15d76f30f43d`:
  inspect the image and labels, confirm public anonymous access, record build/push/job
  timings and size from available GitHub evidence, and pull the digest without changing
  the running container. Record unavailable summary metrics explicitly; the first timed
  live VPS pull and recurring release measurements begin in `ops-010`.
- Add a production Compose file that runs the approved GHCR digest without a build,
  preserving the current environment, loopback port, restart policy and readiness check.
- Add and test a guarded manual deployment path with digest validation, a server lock, disk
  check, timed pull, controlled migration, bounded external HTTPS smoke, release state
  and rollback only to an image proven compatible with the resulting schema. Retain the
  current and previous working images only.
- Move migration execution out of image startup so it runs once as a controlled release
  step, after verification on the development database. Update tests and the deployment
  runbook while keeping the existing manual emergency path.
- Before merge, verify the release with a short disposable Docker, PostgreSQL and HTTPS
  gate: a successful same-schema release, a migration failure that leaves the old service
  running, a readiness or HTTPS failure with compatible rollback, and safe image retention.
  Focused tests cover rejection, state and interruption; the extended fault matrix moves
  to `ops-011-release-verification`.

### Out of scope

- No automatic SSH deployment from GitHub, GitHub Environment or deploy credential;
  those belong to `ops-010`.
- No production deployment of the new image or live rollback within `ops-009`;
  those are the first gate of `ops-010` after the merge.
- No automatic database downgrade, host-wide SSH/firewall changes, new service,
  application API change or monitoring daemon.
- Extended disposable fault injection and recurring regression runs are deferred to
  `ops-011`; the short core gate remains required before archiving this change.

## Capabilities

### New Capabilities

- `image-deployment`: a tested manual, digest-pinned release path for the VPS with a controlled
  migration, bounded verification, state, rollback and measured image pull.

### Modified Capabilities

- `container-image`: the image no longer runs migrations on every startup; the
  release process runs them once before serving the new image.

## Impact

- **Layers:** deploy, db, ci, docs.
- **Files:** production Compose file, Docker entrypoint, deployment and rollback
  scripts, tests and `docs/ci-cd/deployment.md`.
- **External systems:** GHCR (anonymous digest pull) and the VPS Docker host for a
  read-only image pull; live production release and Neon migration follow in `ops-010`.
