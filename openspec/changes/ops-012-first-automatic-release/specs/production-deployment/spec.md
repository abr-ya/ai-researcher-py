# Spec Delta

## ADDED Requirements

### Requirement: Releases of verified master commits are automatic

After the first verified automatic release, a successful publication of a verified `master` push SHALL be released to production through the restricted automatic trigger without operator action, under the guarantees of the `automatic-image-deployment` specification.

#### Scenario: A later master push is published

- **WHEN** a `master` push passes CI and its publication succeeds after the first verified automatic release
- **THEN** production is released to that publication's immutable digest without operator action

#### Scenario: An automatic release fails

- **WHEN** an automatic release fails at any guarded stage
- **THEN** the failure is visible in the release workflow, the guarded rollback or manual-recovery result is preserved, and the release is not reported as successful

### Requirement: The first automatic release is verified and recorded as the delivery baseline

The first automatic release SHALL be verified live before it is recorded as successful: the running production image SHALL match the published digest and the external HTTPS smoke SHALL pass. Its delivery baseline — stage durations and the CI-created-to-verified-production elapsed time — SHALL be recorded with SHA, digest and UTC timestamps.

#### Scenario: The first automatic release is confirmed

- **WHEN** the activating `master` push has been published and deployed automatically and the operator verifies the running image and the smoke result
- **THEN** the release outcome and timing baseline are recorded with the run's identity, and the release counts as successful only when both checks pass

### Requirement: The manual guarded deploy path remains the emergency route

The manual guarded digest deploy path SHALL remain available for releasing or recovering production outside the automatic path, and SHALL produce the same release records.

#### Scenario: The operator recovers production manually

- **WHEN** production must be released or recovered outside the automatic path
- **THEN** the existing manual guarded deploy path performs the release and records its result and timings like an automatic release
