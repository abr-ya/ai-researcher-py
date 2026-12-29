## ADDED Requirements

### Requirement: CI database provisioning tolerates an image registry failure

The check pipeline SHALL try a second public source for the same PostgreSQL variant when its preferred image source cannot be pulled. Image attempts SHALL be bounded. The test step SHALL run only after the disposable database is healthy, and provisioning SHALL fail if no source or healthy database is available.

#### Scenario: Preferred registry is unavailable

- **WHEN** the preferred PostgreSQL image pull fails and the alternate public source succeeds
- **THEN** the pipeline starts the disposable PostgreSQL from the alternate source and runs the test step after it becomes healthy

#### Scenario: Neither registry can supply the image

- **WHEN** all bounded image attempts fail
- **THEN** the check job fails before running the test step and reports the provisioning failure

#### Scenario: The database does not become healthy

- **WHEN** an image is pulled but the disposable PostgreSQL does not become healthy within the bounded readiness period
- **THEN** the check job fails before running the test step
