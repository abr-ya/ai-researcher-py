# Spec Delta

## ADDED Requirements

### Requirement: Production runs a verified immutable release image

After the first image cutover, the production application SHALL run the GHCR image by immutable digest from a successful publication of the selected `master` commit. The operator SHALL verify that the running image matches that digest and that the external HTTPS release smoke check passes before recording the cutover as successful.

#### Scenario: First digest cutover succeeds

- **WHEN** an operator releases the image published for a successful `master` CI run and the release smoke check passes
- **THEN** the running production container matches the selected immutable digest, the external HTTPS API is healthy, and the release is recorded as successful

#### Scenario: Image identity or external service cannot be verified

- **WHEN** the published SHA and digest cannot be linked to the selected `master` commit, the running image identity differs, or external HTTPS verification fails
- **THEN** the cutover is not recorded as successful and the existing guarded release failure rules apply
