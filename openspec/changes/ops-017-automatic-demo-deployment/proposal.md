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
- Trigger the whole path manually from GitHub Actions (`workflow_dispatch`) and verify
  the published result over HTTPS — the login page is reachable, the served revision
  matches the requested SHA, and referenced assets resolve — with the existing
  `--rollback <sha>` as the recovery path (DEP-001 audit included).

Out of scope: automatic triggering on a `master` push and per-component target selection
(`ops-018-selective-demo-release`); selective API release semantics; combined
API+demo release ordering; host key/account provisioning, tester management and Nginx
configuration (operator tasks, documented but not automated); any Node.js runtime on the
VPS; contract-breaking frontend/API changes.

## Capabilities

### New Capabilities

- `demo-artifact-delivery`: verified construction, packaging, restricted delivery and
  host-side publication of the demo client artifact, including the integrity checks the
  host performs before staging and the provenance guarantees the workflow reports.

### Modified Capabilities

- `demo-hosting`: the versioned-publication requirement gains a second accepted input —
  publication from a verified staged artifact directory delivered by the restricted
  channel, in addition to the existing operator build from a clean checkout. The
  versioned layout, atomic switch and rollback behavior are unchanged.

## Impact

- Layer: `deploy`, `ci`, `docs`. No application code (`app/`) changes.
- `.github/workflows/`: a new manually triggered workflow builds, packages, delivers and
  reports; the existing CI and release workflows are only read, not altered (their
  semantics are audited under DEP-001 before any later change).
- `ops/publish-demo.sh`: gains a staged-input mode; the current behavior stays available.
- VPS: one new forced-command account/key (operator-provisioned), the existing
  `/opt/ai-researcher-demo` store, and the existing host release lock.
- Planning source: `docs/ci-cd/automatic-demo-deployment-backlog.md` (DEP-001–DEP-004 of
  the automatic demo deployment plan).
