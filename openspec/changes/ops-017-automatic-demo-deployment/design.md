# Design

## Context

The pieces this change assembles already exist and are verified separately: the CI
`demo-client` job builds the client from the locked dependencies on every push; the API
release path proves the pattern of a verified identity delivered through a forced-command
SSH channel (`ops/release-trigger.sh`, `ops-011`); and `ops/publish-demo.sh` already
implements immutable `versions/<full-sha>/` storage, the atomic `current` switch and
`--rollback <sha>`. What is missing is everything between them: packaging, delivery, and a
publication mode that does not require a clean checkout at HEAD on the host. Constraints:
no Node.js on the VPS, the host is shared (its SSH policy is `debt-003` and out of scope
here), the operator's Windows workstation cannot run the release path locally, and the
existing API workflow semantics must not change (audited under DEP-001 before `ops-019`
touches them). Manual workflow delivery/publish wiring and live HTTPS verification belong
to the follow-up `ops-018-react-production-release`.

## Goals / Non-Goals

**Goals:**

- A verified, sealed demo artifact built at the tested `master` SHA and delivered through
  a restricted forced-command channel into a verified staging directory.
- Host-side validation of everything the client sends: identity, size, shape, content,
  and staged publication into the immutable store under the host release lock.
- Zero changes to the API release path, its key, its account or its workflow.

**Non-Goals:**

- Manual `workflow_dispatch` delivery/publish wiring, the `react-production` GitHub
  Environment, post-switch HTTPS verification/reporting, operator documentation and
  authorized real-release evidence (`ops-018-react-production-release`).
- Automatic triggering on `master` pushes and per-component target selection
  (`ops-019-selective-demo-release`).
- Host account/key provisioning, tester management and Nginx configuration - documented
  operator steps, not automation.
- Any retention pruning of published demo versions beyond keeping the previous version
  reachable for open browser sessions.

## Decisions

1. **A separate `workflow_dispatch` workflow, not an extension of `release.yml`.**
   The API pipeline is verified end to end; a manual demo workflow beside it cannot break
   it and can later be wrapped by `ops-019`'s orchestration. Alternative: extend
   `release.yml` with demo jobs - rejected for this change because it mixes a manually
   triggered path into a `workflow_run`-gated pipeline before the DEP-001 audit has
   confirmed the interaction. This change adds the package/verify base of the workflow;
   the delivery/publish and live verification jobs are wired in
   `ops-018-react-production-release`.

2. **The input is a full `master` SHA that must have passed CI.** The workflow accepts a
   SHA, verifies it is reachable from `origin/master` and that the CI run for that SHA
   concluded successfully, and fails closed otherwise. Alternative: accept any ref —
   rejected: the release must provably publish a tested commit.

3. **Artifact: one `tar.gz` of `demo/dist` with an internal manifest and a SHA-256
   sidecar value in the request.** The manifest records the source SHA and build
   metadata; the checksum travels in the request so the host can validate the stream
   before extraction. Alternative: publish the bundle to GHCR as an OCI artifact —
   rejected: the host has no container runtime need for static files and it would add a
   registry dependency to a path that a forced command serves better.

4. **Delivery mirrors the `ops-011` forced-command pattern with its own account.** A
   root-owned, non-writable script installed outside the checkout accepts exactly
   `<40-hex sha> <sha256> <byte-size>` with the archive on stdin, re-execs as the
   publishing account, and stages into `/opt/ai-researcher-demo/.staging/<sha>/` — never
   the live tree. It enforces size and file-count limits, rejects traversal names,
   symlinks, hardlinks and special files, and extracts unprivileged. Alternatives
   considered and rejected: reusing the API deploy key (broadens an existing credential,
   against the plan's hard rule) and HTTPS upload endpoints (a new public attack surface
   on a shared host).

5. **`publish-demo.sh` gains a staged mode instead of a new script.** A flag such as
   `--staged <dir>` performs the same verification, takes the existing host release lock,
   publishes into the immutable store and switches `current` atomically; the default
   clean-checkout mode stays untouched. Idempotency: if `versions/<sha>/` already exists,
   compare content; identical → reuse and re-switch, conflicting → fail. This keeps one
   publication code path for both inputs, which is exactly what the `demo-hosting` delta
   requires.

## Risks / Trade-offs

- [A new server account widens the shared host's surface] → it accepts one fixed command
  with validated arguments only, mirroring the audited `ops-011` pattern; the host-wide
  SSH policy remains `debt-003`, untouched here.
- [Archive extraction is the classic delivery exploit] → validate every entry name before
  extracting, enforce size and file-count ceilings, extract unprivileged into a staging
  directory outside the live tree, and never chown to a privileged user.
- [Checksum is not authentication] → provenance comes from the authenticated workflow
  identity plus the expected SHA plus the checksum; the host refuses anything the
  authenticated request did not name.
- [`workflow_dispatch` lets a human pick any ref] → the run re-verifies CI success for
  the exact SHA and fails closed; the button is not a trust bypass.
- [Open browser sessions pin hashed assets of the previous version] → versions are never
  overwritten and the previous version stays on disk; pruning is deliberately out of
  scope.

## Migration Plan

Nothing to migrate: the workflow/package additions are additive, `publish-demo.sh` keeps
its current default mode, and staged publication writes a new version directory without
touching the API container, the database or the currently served demo until the atomic
switch. Rollback stays the existing `ops/publish-demo.sh --rollback <sha>`; the API path
is unaffected by either direction. Wiring the manual release, Environment and live HTTPS
verification is tracked in `ops-018-react-production-release`.

## Open Questions

- None for this change: staging directory naming and size/file-count ceilings are fixed by
  the implemented helper (`MAX_ARCHIVE_BYTES=33554432`, `5000` members, `64 MiB`
  uncompressed). The manual release smoke checks are settled in
  `ops-018-react-production-release`.
