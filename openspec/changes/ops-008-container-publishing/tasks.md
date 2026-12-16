# Tasks

## 1. Candidate image and security

- [ ] 1.1 Audit the Docker build context, runtime layers, target architecture and
      existing Dockerfile against the public-image decision. Verify with a local build,
      image/history inspection and an explicit record of excluded files and secrets;
      stop before publishing if private data appears.
- [ ] 1.2 Add focused workflow/image contract tests for the publishing gate, the public
      image constraints and image identity. Verify the tests fail for an unsafe
      workflow or candidate and pass for the intended configuration.

## 2. Publishing workflow

- [ ] 2.1 Create `release.yml` with a completed-`CI` trigger and job gate for a
      successful push to `master`; check out only the run's `head_sha`, leave `ci.yml`
      unchanged and give the publishing job only `contents: read` and `packages: write`.
      Verify the workflow contract tests cover failed CI and pull-request runs.
- [ ] 2.2 Build the existing Dockerfile for the VPS architecture, attach source and
      revision labels, publish a full-SHA tag to GHCR and expose its immutable digest.
      Verify the tag, label and digest resolve to the checked SHA; a rerun does not
      silently replace an already selected digest.
- [ ] 2.3 Measure and report build time, registry publication time, total publishing-job
      time and uncompressed image size with the SHA and digest in every run summary.
      Verify a successful run contains all fields and a failed run reports completed
      stages without claiming publication success.

## 3. First publish and plan handoff

- [ ] 3.1 Inspect the first candidate before public visibility, publish it, set or
      confirm public GHCR visibility, and verify a read-only pull of the digest
      without changing the running production container. Record the first build and
      publication timings and the image size in the change verification notes.
- [ ] 3.2 Update the long-lived plan with per-release timing ownership: build and
      publish in `ops-008`, VPS pull in `ops-009`, push-to-smoke in `ops-010`, and
      first-release baseline plus repeat-run comparison in `ops-011`. Verify the
      roadmap and backlog define the same timestamps and success endpoint.
- [ ] 3.3 Run Ruff, the full pytest suite against disposable PostgreSQL, strict
      OpenSpec validation and `git diff --check`; record their results and verify
      only this change's files are modified.

## Workflow follow-up

- Obtain approval for each commit stage. Archive on this branch with the backlog row
  marked Done after all tasks pass; do not merge or push without explicit request.
