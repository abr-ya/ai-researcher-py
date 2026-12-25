# demo-artifact-delivery Specification

## Purpose

Defines how the demo client artifact is built from the exact tested commit, delivered to
the production host through a channel that cannot be broadened from the client side, and
published from a verified staging directory - so the served demo provably comes from the
commit that passed the required checks.

## Requirements

### Requirement: The delivered artifact is built from the exact tested commit

The demo artifact SHALL be built by the workflow at the exact full commit SHA that passed
the required checks, using the locked client dependencies, and packaged as an immutable
archive with a manifest recording the source SHA, build metadata and a SHA-256 checksum of
the archive. The artifact SHALL be consumed as built and SHALL NOT be rebuilt downstream.

#### Scenario: A release run packages the tested commit

- **WHEN** a demo release run starts for a commit that passed the required checks
- **THEN** it checks out that exact SHA, installs the locked dependencies, builds the
  client and packages the built output together with its manifest
- **AND** the archive's recorded SHA matches the checked-out commit

#### Scenario: An artifact without provenance is refused

- **WHEN** an archive arrives without a manifest, without a source SHA, or without a
  checksum
- **THEN** the release refuses to deliver or publish it and nothing is staged

### Requirement: Delivery uses a restricted channel separate from the API deploy key

The artifact SHALL travel through a dedicated SSH key and forced command that are separate
from the existing API deployment key and account, with the request treated as untrusted
input validated against a fixed request format. The API deployment key and account SHALL
remain unchanged, and a checksum match alone SHALL NOT be accepted as authentication.

#### Scenario: A validated upload is accepted

- **WHEN** the workflow connects with the dedicated demo delivery credential to the
  verified host and sends a well-formed upload for a known requested SHA
- **THEN** the host accepts only that project's demo upload operation and stages the
  archive outside the live tree

#### Scenario: An arbitrary or malformed request is refused

- **WHEN** the credential is used for an arbitrary command, a client-chosen path, an
  oversized upload, or an archive that is malformed or contains traversal entries,
  symlinks, hardlinks or special files
- **THEN** the host rejects the request without staging anything and the live tree is
  unchanged

#### Scenario: A mismatched artifact is refused

- **WHEN** the delivered archive's recorded SHA or checksum differs from the requested
  one
- **THEN** the upload is refused and nothing is staged

### Requirement: The host publishes only from a verified staging directory

Publication SHALL consume only a staging directory the host has verified against the
requested SHA, SHALL hold the existing host release lock, and SHALL write the artifact
into the immutable `versions/<full-sha>/` store with an atomic `current` switch. The host
SHALL NOT require a Node.js runtime or a repository checkout for this path.

#### Scenario: A verified staged artifact is published

- **WHEN** publication runs on a staging directory that passed verification
- **THEN** a new immutable versioned directory with its manifest appears and `current`
  switches atomically to it while the previous version remains available

#### Scenario: An identical artifact is reused, not overwritten

- **WHEN** the same SHA is delivered again with content identical to the already
  published version
- **THEN** publication verifies the match and reuses the existing version instead of
  overwriting it

#### Scenario: Conflicting content under the same SHA fails

- **WHEN** content under an already published SHA differs from the delivered artifact
- **THEN** publication fails and `current` is unchanged

### Requirement: The manual release verifies and reports the published result

After the switch, the manual release SHALL verify over HTTPS that the login page is
reachable, the served revision equals the requested SHA, and referenced assets resolve. It
SHALL report the requested and served SHA, completed stages, timings and final outcome; a
failed verification SHALL fail visibly without claiming success, and the documented
rollback SHALL remain available without touching the API service or the database.

#### Scenario: A successful release is reported

- **WHEN** the atomic switch completes and the HTTPS checks pass for the requested SHA
- **THEN** the run reports success with the requested and served SHA, the completed stage
  timings and the verification result

#### Scenario: A failed verification is reported, not hidden

- **WHEN** a post-switch HTTPS check fails within its bound
- **THEN** the run fails visibly, reports the last completed stage, and the operator can
  restore a previous version with the documented rollback without touching the API
  service or the database
