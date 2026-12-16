# Design

## Context

See `proposal.md` for motivation and the two delta specs for behavior. The VPS currently builds the default `docker-compose.yml` image from source. `docker/entrypoint.sh` runs `alembic upgrade head` on every start, while `ops/smoke-test.sh` already checks the public HTTPS API. The server has about 3.7 GB free on a 9.4 GB disk in the last recorded audit; remeasure before pulling. The existing CI workflow remains secret-free and read-only.

The first GHCR publish for `c6e9de90b8406454c1721e12246b15d76f30f43d` succeeded on 2026-12-16. Its SHA tag resolves anonymously; the observed multi-platform index digest is `sha256:4840803de120d5183baf6cf59b34dd06ec363adf0fe95e1ecb558863042e44ed`. The GitHub publish job completed successfully, but its exact step-summary metrics and OCI labels still require inspection. This first image contains the old migration-on-start entrypoint, so it is an audit and read-only VPS pull target, not the image for the new release path. The current GHCR package is already public; the planned gate can verify that fact but cannot retroactively inspect it before publication. The local candidate audit in `ops-008` preceded publication.

## Goals / Non-Goals

**Goals:** Prepare and test a deterministic, recoverable manual release of a later verified image on this VPS. Keep current runtime settings and public API behavior. Capture first-publish evidence and measure the first read-only VPS pull.

**Non-Goals:** A live production release of the new image before this change is archived, a remote trigger, a new credential or environment, a continuous monitoring service, database downgrade, or host-wide configuration change.

## Decisions

### D1: Audit the first publish separately from the first deployable image

Read the successful `CI` and `Publish image` run for the same full SHA. Capture the workflow summary's build, push and job seconds, uncompressed bytes and cached-step count. Pull the tag to a disposable local image store and inspect architecture, non-root user, OCI source/revision, contents and the manifest digest; verify the public anonymous pull. On the VPS, pull by the approved top-level digest and verify the running container image ID and health did not change. Record the evidence in the change or deployment runbook without secrets. Do not select this old-entrypoint image for the new migration process. The first deployment uses the image published after `ops-009` merges to `master` and CI succeeds; it is the first gate of `ops-010`.

**Alternative:** deploy the first published image immediately. Rejected because its startup runs migrations on every restart, contrary to the new release contract.

### D2: Separate production Compose from the existing build path

Add `compose.prod.yml` with the same single `api` service settings as `docker-compose.yml`, but use `image: ${IMAGE_DIGEST:?}` and omit `build`. The deploy script sets the same Compose project name as the existing VPS stack, `ai-researcher`, so Compose replaces that service rather than creating a second stack. Keep the existing file as the manual source-build emergency route and for local use. Validate resolved Compose configuration without printing secrets. The image reference is accepted only if it matches the exact `ghcr.io/abr-ya/ai-researcher-py@sha256:` prefix and 64 lowercase hex characters; never accept a mutable tag or arbitrary registry.

**Alternative:** rewrite the default Compose file. Rejected because it would remove the documented local and emergency build path.

### D3: Make migration a release command, not startup behavior

Change `docker/entrypoint.sh` to launch the server without Alembic. Invoke `alembic upgrade head` once from the selected image through a one-off Compose container with the production environment, before replacing the current service. Verify the migration on the Neon `dev` branch and disposable test database first. Read the current and target Alembic revisions. If they differ, require documented proof that the previous image works with the new schema before allowing automatic rollback; absence of proof stops the release for manual recovery. A migration failure leaves the existing container running and is not followed by a database downgrade.

**Alternative:** retain startup migration and add a separate migration command. Rejected because it would run Alembic twice and again on every restart.

### D4: Run a locked, staged deploy with atomic state

Implement `ops/deploy.sh` for execution in `/opt/ai-researcher` under the existing operator account. It validates the digest, acquires a non-blocking `flock`, checks available disk space against the candidate image plus rollback reserve, and refuses changes if the check cannot be made. It records monotonic pull seconds and whether the candidate was cached. Before a production change, write a restricted release-state file atomically (temporary file in the same directory, rename) with current and previous image identities, target digest and stage. Reconcile this file with the actual container image at each invocation; an unresolved mismatch stops for manual inspection. Record every stage and failure, and avoid storing secrets. A retry of the already healthy current digest reports success without restarting the service.

After the preflight and migration, set `IMAGE_DIGEST` for `docker compose -p ai-researcher -f compose.prod.yml up -d --no-build`, wait for Docker health within a fixed bound, then run a bounded release smoke check against `https://31.187.73.201.sslip.io` using the existing smoke script's API checks. Use the script's lightweight mode and enforce an overall timeout, since individual requests are bounded but the whole script currently is not. Record success only after the external check passes. The brief Compose replacement interruption is accepted by the agreed release design.

**Alternative:** rely on Compose health alone. Rejected because Nginx, TLS and authenticated API behavior are the release gate.

### D5: Roll back only to a compatible, verified prior digest

Keep the previous image and its Compose configuration identity. If the new image fails readiness or smoke, automatically restore the prior image only when compatibility with the current database schema was established before migration; run the same bounded health and HTTPS checks. Record rollback success or failure separately, while returning a failure exit code for the attempted release. If compatibility is unknown or the old image cannot be restored, leave explicit failed state and require manual recovery. Never downgrade Neon automatically. For the first transition, record the source-built image ID and verify `ai-researcher:0.1.0` still points to it; rollback uses the existing `docker-compose.yml` with `--no-build`. Subsequent rollback uses the stored previous GHCR digest through `compose.prod.yml`.

**Alternative:** always switch the image back on failure. Rejected because the old application might not understand a migrated schema.

### D6: Retain only safe project images

After a successful release, keep the current and previous working images and any image used by a container. Remove only older unused images with the exact project GHCR repository identity, after rechecking references. Never run global image or builder pruning as part of this script; the host runs other applications. Report before/after free disk space.

**Alternative:** `docker image prune -a`. Rejected because it may remove unrelated images on the shared VPS.

## Risks / Trade-offs

- **GHCR index versus platform digest:** The published tag can resolve to an OCI index with an attestation manifest. Record the top-level digest used for deployment and verify its `linux/amd64` child; do not silently substitute one for the other.
- **Disk estimate is stale:** Refresh free space and image size on the VPS before choosing a conservative pull threshold; stop on uncertainty rather than deleting unrelated images.
- **First release crosses image formats:** The old image was built on the VPS and has no GHCR digest. Preserve its image ID and a manual source-build emergency procedure; prove the transition and rollback on a disposable environment before production.
- **Failed migration may partially change Neon:** No automatic downgrade; stop, preserve logs and use a documented database recovery plan. Compatibility must be established before the migration step.
- **Public image was already visible:** Treat the first publish check as a deployment gate and record the historical ordering honestly.
- **Existing smoke script has long optional checks and writes a report:** Use bounded lightweight checks for the release gate; keep the full maintenance checks outside the timed deploy path.

## Migration Plan

1. Complete the first-image audit and read-only VPS digest pull. Confirm the production container remains unchanged.
2. Implement and test Compose, entrypoint, migration command, stateful deploy, smoke and rollback against disposable Docker/PostgreSQL. Apply and verify migrations on the Neon `dev` branch. Document the first-release and emergency procedures.
3. Validate, archive and merge `ops-009` under the normal project workflow. No production service change is made by this merge.
4. As the first gate of `ops-010`, verify successful CI and GHCR publication of the new `master` SHA and inspect its labels and digest. On the VPS, update the checkout, capture the old container image ID, check free disk, run the manual digest deployment and record pull seconds, readiness and external smoke results.
5. In `ops-010`, exercise a safe rollback and redeploy, verifying that the prior image and schema remain compatible before enabling the automatic trigger.
