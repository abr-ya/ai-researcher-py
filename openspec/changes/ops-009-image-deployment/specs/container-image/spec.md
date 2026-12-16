# Spec Delta

## MODIFIED Requirements

### Requirement: The schema is at head when the container starts

Before a new production image serves requests, the release process SHALL apply the same
Alembic migration chain used in development and tests. An ordinary container start or
restart SHALL NOT run migrations; the release SHALL run them as a separate controlled step.

#### Scenario: The database is empty or behind

- **WHEN** a release targets a database without a schema or at an older revision
- **THEN** the controlled migration step reaches head before the new container serves its
  first request

#### Scenario: The database is already at head

- **WHEN** a release targets a database already at the head
- **THEN** the separate migration step succeeds without changing the schema and the server
  starts

#### Scenario: The running container restarts

- **WHEN** an existing container restarts after a process failure
- **THEN** the server starts without invoking Alembic again
