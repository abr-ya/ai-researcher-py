# test-environment Specification

## Purpose
Defines how the automated suite obtains its database, so that a test run is isolated from the
production database, starts from the production schema and cannot leave state behind for the
next test.

## Requirements

### Requirement: The suite refuses to run without a test database

The test run SHALL take its database from `TEST_DATABASE_URL` and SHALL stop before executing
any test when that variable is absent or empty. It SHALL NOT fall back to `DATABASE_URL` or to
any default connection string.

#### Scenario: No test database is configured

- **WHEN** a developer runs the test suite without `TEST_DATABASE_URL`
- **THEN** the run stops with a message that names the variable, and no test executes

#### Scenario: A production connection string is present

- **WHEN** the environment carries `DATABASE_URL` but not `TEST_DATABASE_URL`
- **THEN** the run still stops and never connects to the database named by `DATABASE_URL`

### Requirement: The test schema comes from the migrations

The test database SHALL be brought to the head of the Alembic revision chain by the same
migrations that build production, before the first test executes.

#### Scenario: The suite starts against an empty database

- **WHEN** the test suite starts against a reachable test database without a schema
- **THEN** the migrations run to the head and the research table exists before the first test

#### Scenario: The suite starts against an outdated schema

- **WHEN** the test database already holds an older revision
- **THEN** the migrations bring it to the head before the first test

### Requirement: Every test starts from a clean table

Each test SHALL start with an empty research table, so that no test depends on the order of
the run or on data left by an earlier test.

#### Scenario: A test stores a record

- **WHEN** one test creates a research record and the next test lists research
- **THEN** the second test sees no record from the first one

### Requirement: The test database is disposable

The project SHALL provide a container definition that starts a local PostgreSQL for the suite,
keeps its data out of the working tree and discards it when the container is removed.

#### Scenario: The container is started and removed

- **WHEN** a developer starts the test container, runs the suite and removes the container
- **THEN** the database answered the suite and no database file remains in the repository

### Requirement: The suite covers the published contract against PostgreSQL

The suite SHALL exercise the published HTTP contract against the test database: health and
readiness, create, list, get and delete of research, the validation rules, the API key matrix
and the error envelope.

#### Scenario: The contract is exercised on PostgreSQL

- **WHEN** the suite runs against the test database
- **THEN** health, readiness, the research endpoints, validation, authorization and errors are
  covered by tests that use the real database rather than a fake
