# Spec Delta

## ADDED Requirements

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
