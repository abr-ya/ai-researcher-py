# Tasks

## 1. Candidate image and security

- [x] 1.1 Audit the Docker build context, runtime layers, target architecture and
      existing Dockerfile against the public-image decision. Verify with a local build,
      image/history inspection and an explicit record of excluded files and secrets;
      stop before publishing if private data appears.
- [x] 1.2 Add focused workflow/image contract tests for the publishing gate, the public
      image constraints and image identity. Verify the tests fail for an unsafe
      workflow or candidate and pass for the intended configuration.

## 2. Publishing workflow

- [x] 2.1 Create `release.yml` with a completed-`CI` trigger and job gate for a
      successful push to `master`; check out only the run's `head_sha`, leave `ci.yml`
      unchanged and give the publishing job only `contents: read` and `packages: write`.
      Verify the workflow contract tests cover failed CI and pull-request runs.
- [x] 2.2 Configure the workflow to build the existing Dockerfile for the VPS
      architecture, attach source and revision labels, publish a full-SHA tag to GHCR
      and expose its immutable digest.
      Verify locally that the workflow binds these to the checked SHA and refuses to
      replace an existing SHA tag; verify the first registry digest in `ops-009`.
- [x] 2.3 Instrument build time, registry publication time, total publishing-job time
      and uncompressed image size with SHA and digest in each run summary. Verify the
      workflow's success and failure reporting contracts locally; collect actual first
      run values in `ops-009`.

## 3. Plan handoff and checks

- [x] 3.1 Update the long-lived plan with timing ownership: build and publish
      instrumentation in `ops-008`, first GHCR run and VPS pull in `ops-009`,
      push-to-smoke in `ops-010`, and first complete baseline plus repeat-run
      comparison in `ops-011`. Verify the roadmap and backlog use the same timestamps
      and success endpoint.
- [x] 3.2 Run Ruff, the full pytest suite against disposable PostgreSQL, strict
      OpenSpec validation and `git diff --check`; record their results and verify
      only this change's files are modified.

## Workflow follow-up

- Obtain approval for each commit stage. Archive on this branch with the backlog row
  marked Done after all tasks pass. The first live GHCR checks now open `ops-009`.
