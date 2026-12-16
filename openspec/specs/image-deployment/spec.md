# image-deployment Specification

## Purpose

Defines the manual production release path for a verified GHCR image by immutable digest, including safe migration, bounded verification, recovery and release measurements.

## Requirements

### Requirement: The first published image is verified before production use

The operator SHALL verify the first published image's CI linkage, identity, public access, size and available timings before production use. Unavailable summary metrics SHALL be identified as unavailable; GitHub job-step timestamps MAY provide timing evidence. The first timed live VPS pull is measured after this change merges.

#### Scenario: First image passes the gate

- **WHEN** the first successful `master` publish is reviewed
- **THEN** its full SHA tag, source and revision labels, digest, size and available timing evidence are recorded, any unavailable cache count or summary timing is identified as such, and its digest can be pulled anonymously without changing the running production container

#### Scenario: Published identity or report is incomplete

- **WHEN** the image, its CI linkage or its publish report fails verification
- **THEN** the image is not deployed and the failure is recorded for correction

### Requirement: Manual release selects an approved immutable image

The manual production release path SHALL accept only a digest in the project's GHCR repository and SHALL start that image without building source on the VPS. It SHALL preserve runtime secrets, loopback binding, readiness checks, restart policy and the external database when invoked.

#### Scenario: Valid image is selected

- **WHEN** an operator selects `ghcr.io/abr-ya/ai-researcher-py@sha256:<64 lowercase hexadecimal characters>`
- **THEN** the release path runs that exact image digest with the established runtime configuration

#### Scenario: Image reference is unsafe

- **WHEN** an operator supplies a tag, another repository or a malformed digest
- **THEN** the release stops before changing production

### Requirement: A release is serialized and checks capacity

The release SHALL hold an exclusive host lock and check available disk capacity before pulling or changing the running service. It SHALL reject a concurrent release without altering the current one.

#### Scenario: Another release holds the lock

- **WHEN** a second release starts while the first holds the host lock
- **THEN** the second release exits without pulling or changing the service

#### Scenario: Disk capacity is insufficient

- **WHEN** the preflight cannot establish enough free space for the candidate and rollback image
- **THEN** the release stops before pulling or changing the service

### Requirement: The image pull is measured on every release

The release SHALL report the selected digest, pull duration, result and whether the image was already present locally. A failed pull SHALL leave the running service and recorded working release unchanged.

#### Scenario: Candidate must be downloaded

- **WHEN** the selected digest is absent from the VPS image store
- **THEN** the release records the time spent pulling it and reports a downloaded result

#### Scenario: Candidate is cached

- **WHEN** the selected digest is already present on the VPS
- **THEN** the release records the pull duration and reports that it was cached

### Requirement: Production migrations are controlled and compatible

The release SHALL compare the database revision with the candidate image's Alembic head. If they differ, it SHALL run the candidate's migration chain once as a separate step after development-database verification. If a previous image exists, the operator SHALL first prove that image serves with the resulting schema. Startup migrations alone do not prove compatibility. Migration failure SHALL block the new image; no automatic downgrade SHALL occur.

#### Scenario: Migration succeeds

- **WHEN** a verified image is released with compatible migrations and the database is behind the candidate head
- **THEN** one controlled migration reaches head before the new image begins serving

#### Scenario: Schema is already at head

- **WHEN** the database revision matches the candidate head
- **THEN** the release skips `alembic upgrade head` and proceeds to verify the new image

#### Scenario: Migration fails

- **WHEN** the controlled migration step fails
- **THEN** the new image is not started, the failure is reported and the database is not automatically downgraded

#### Scenario: First transition changes the schema

- **WHEN** a digest release over the source-built image would change the database revision
- **THEN** the release requires evidence that the source-built image can serve against the resulting schema before migrating; its migration-on-start entrypoint alone is insufficient

### Requirement: The new release is verified before success is recorded

The release SHALL wait for container readiness and verify the external HTTPS API within a fixed timeout. It SHALL record a new current digest only after verification succeeds; a repeated release of that digest SHALL be safe and report its outcome.

#### Scenario: New image becomes healthy

- **WHEN** the new container passes readiness and the bounded external HTTPS smoke test
- **THEN** the release is marked successful and its digest becomes current

#### Scenario: Verification times out or fails

- **WHEN** readiness or external HTTPS verification fails within its bound
- **THEN** the release is marked failed and rollback is considered

### Requirement: Rollback is conditional and preserves failure evidence

The release SHALL retain the previous working image identity and configuration. On a failed deployment it SHALL restore and reverify the previous image only when that image is compatible with the database schema; otherwise it SHALL stop and require manual recovery. A successful rollback SHALL NOT turn the failed release into success.

#### Scenario: Previous image is schema compatible

- **WHEN** verification of the new image fails and the previous image can use the current schema
- **THEN** the previous image is restored and checked through HTTPS, while the attempted release remains failed

#### Scenario: Compatibility is not established

- **WHEN** verification fails and compatibility of the previous image with the current schema cannot be established
- **THEN** no automatic image rollback or database downgrade occurs and manual recovery is required

#### Scenario: First transition fails verification

- **WHEN** the first digest release over the source-built image fails verification
- **THEN** the source-built image is restored and reverified only if compatibility with the current schema was established; otherwise the release requires manual recovery while preserving its failure record

### Requirement: Release state and image retention support recovery

The release SHALL persist its current, previous and in-progress image identities atomically, recover or safely stop after interruption, and retain the current and previous working project images. Cleanup SHALL remove only unused images owned by this project and SHALL NOT affect other applications on the shared host.

#### Scenario: Release is interrupted

- **WHEN** an operator retries after a process interruption
- **THEN** the recorded state and actual running digest are reconciled before another production change, and an already-switched image is reverified without pulling or migrating again

#### Scenario: Successful release is cleaned up

- **WHEN** a release succeeds and older project images are unused
- **THEN** the current and previous working images remain available and only eligible project images are removed
