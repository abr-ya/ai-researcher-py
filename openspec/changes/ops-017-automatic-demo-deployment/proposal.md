# Proposal

## Why

Publishing the demo client today is a fully manual sequence — build it locally, copy the
output to the VPS, and run `ops/publish-demo.sh` there by hand. The build that reaches
production has no provenance chain to the commit that CI actually tested, the delivery
channel is an interactive SSH session, and the operator's Windows workstation is a
required part of the release path. CI already builds and tests `demo/` on every push, and
the API already has a trusted verified-artifact release path (`ops-008`–`ops-013`); the
demo deserves the same: a tested, sealed artifact and a one-command deployment that never
requires a local build.

## What Changes

- Package the demo client as a verified immutable artifact: a CI job builds `demo/dist`
  at the exact commit SHA that passed the existing checks, wraps it in an archive with a
  manifest (source SHA, build metadata, SHA-256) and consumes it without rebuilding
  (DEP-002).
- Deliver the artifact through a restricted SSH channel: a dedicated key and forced
  command separate from the existing API deploy key, which accepts only a validated
  upload for this project — no arbitrary commands, paths, oversized or malformed
  archives, and no checksum-only trust (DEP-003).
- Adapt `ops/publish-demo.sh` to accept a verified staging directory instead of relying
  on a clean checkout at HEAD: immutable `versions/<full-sha>/` storage, the atomic
  `current` switch, idempotent retry on an identical already-published artifact and
  retained previous versions stay as they are; the host lock is reused; no Node.js lands
  on the VPS (DEP-004).
- The manually triggered workflow, GitHub Environment `react-production`, delivery into
  the manual release path, post-switch HTTPS verification, reporting, operator
  documentation and authorized real-release evidence are split into
  `ops-018-react-production-release` (the remainder of the initial plan's manual release
  work).

Out of scope: manual workflow delivery/publish wiring, post-switch HTTPS verification,
reporting and operator documentation (`ops-018-react-production-release`); automatic
triggering on a `master` push and per-component target selection
(`ops-019-selective-demo-release`); selective API release semantics; combined
API+demo release ordering; host key/account provisioning, tester management and Nginx
configuration (operator tasks, documented but not automated); any Node.js runtime on the
VPS; contract-breaking frontend/API changes.

## Capabilities

### New Capabilities

- `demo-artifact-delivery`: verified construction, packaging and restricted delivery of
  the demo client artifact, including the integrity checks the host performs before
  staging and the provenance guarantees for what is staged and published.

### Modified Capabilities

- `demo-hosting`: the versioned-publication requirement gains a second accepted input —
  publication from a verified staged artifact directory delivered by the restricted
  channel, in addition to the existing operator build from a clean checkout. The
  versioned layout, atomic switch and rollback behavior are unchanged.

## Impact

- Layer: `deploy`, `ci`, `docs`. No application code (`app/`) changes.
- `.github/workflows/`: a new manually triggered workflow builds, packages and verifies
  the artifact; the delivery/publish wiring, reporting and HTTPS verification are added
  by `ops-018-react-production-release`; the existing CI and release workflows are only
  read, not altered (their semantics are audited under DEP-001 before any later change).
- `ops/publish-demo.sh`: gains a staged-input mode; the current behavior stays available.
- VPS: one new forced-command account/key (operator-provisioned), the existing
  `/opt/ai-researcher-demo` store, and the existing host release lock.
- Planning source: `docs/ci-cd/automatic-demo-deployment-backlog.md` (DEP-001-DEP-004 of
  the automatic demo deployment plan; the manual release remainder is tracked in
  `ops-018-react-production-release`).
