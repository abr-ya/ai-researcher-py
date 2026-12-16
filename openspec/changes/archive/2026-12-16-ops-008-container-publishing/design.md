# Design

## Context

`ci.yml` checks pushes and pull requests with a read-only token. The archived `ops-007`
change requires a separate workflow to accept only a successful check of the exact
`master` push SHA. The existing multi-stage Dockerfile uses a locked dependency set and
a non-root runtime; `.dockerignore` excludes local state. The VPS still runs an image
built there; this change prepares a registry image without replacing it.

## Goals / Non-Goals

**Goals:** make an audited image for a verified commit available by immutable digest,
and make build and publication times visible on every publishing run.

**Non-Goals:** no VPS release, SSH key, migration, production secret, automatic rollback
or alert threshold in this change.

## Decisions

### D1: Keep check and publish jobs separate

Use a new `release.yml` triggered by the completed `CI` workflow. Its build job checks
the successful push event, `master` branch and run conclusion before checking out the
run's `head_sha`. `ci.yml` remains untouched. This preserves secret-free PR checks and
matches the contract tests. Adding publishing to `ci.yml` would give the check pipeline
write permissions and is rejected.

### D2: Publish by SHA and preserve the digest

Build for the VPS CPU architecture from the existing Dockerfile, tag the image with the
full commit SHA, add OCI source and revision labels, and expose the resulting registry
digest as a workflow output and in the run summary. The digest, rather than a mutable
tag, is the input to `ops-009`. A `latest` release tag is rejected as an identity.
Publishing the same SHA again must not silently replace a previously selected digest;
the workflow checks for an existing SHA tag and fails or reuses the known digest after
verifying it matches, rather than overwriting it.

### D3: Audit before public visibility

Inspect the candidate image, its history and layers for excluded files and private
data before the first public publish. Use the job's `GITHUB_TOKEN` with `packages: write`
and `contents: read`; no application secret is available to the job. The local image
audit is completed here; `ops-009` checks the first GHCR image before setting the
package public and performs a read-only digest pull. A private package with a stored
VPS pull token is rejected by the owner-ratified `ops-007` design. If inspection
finds private data, stop and revisit that decision before publishing.

### D4: Measure the actual stages on every run

Use UTC wall-clock timestamps for human comparison and a monotonic timer for stage
durations. Report build seconds, registry publication seconds, total publishing-job
seconds, SHA, digest and uncompressed image size in the GitHub run summary; record
completed stages even when a later stage fails. GitHub's built-in job duration remains
available as an independent cross-check. The VPS pull time belongs to `ops-009`; the
push-to-smoke production time belongs to `ops-010`/`ops-011`. No background monitoring
service is needed to measure every real release.

## Risks / Trade-offs

- **Public image leaks private data** → inspect the candidate and built layers before
  changing package visibility; stop on a finding.
- **Registry tag is overwritten on a rerun** → compare the existing SHA tag and digest
  before publication; never claim an overwritten digest as the original release.
- **Timing varies with cache and network** → retain every run's measurements and note
  whether the build used a warm cache; compare similar runs before choosing alerts.
- **No production timing yet** → `ops-011` will validate the full path after the later
  deployment changes are implemented.

## Migration Plan

Add the release workflow and tests, then inspect the local candidate. Merge it to
`master` through the usual PR; `ops-009` checks the first GHCR run, records its digest
and timings, makes the package public after inspection and verifies a read-only pull
before changing production. If publishing fails, stop the workflow; no production
rollback is needed.
