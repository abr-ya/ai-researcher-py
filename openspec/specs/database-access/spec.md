# database-access Specification

## Purpose

Defines how the service reaches PostgreSQL while it handles a request and how the schema of
the database is changed: the configured target, one session per request that is always
closed, a failed request that leaves no transaction open, and schema changes that happen
only through migrations.

## Requirements

### Requirement: The configured connection string selects the database

The service SHALL reach PostgreSQL only through the configured connection string, so that
the environment decides which database the service talks to.

#### Scenario: The connection string is set

- **WHEN** the service handles a database request with a connection string configured
- **THEN** it connects to the database named by that connection string

#### Scenario: The connection string names the provider form

- **WHEN** the connection string arrives in the plain PostgreSQL form the provider hands out
- **THEN** the service connects through the driver of the project without the string being edited by hand

### Requirement: Every request gets its own session

The service SHALL give each request that touches the database its own session, and SHALL
close that session when the request ends, whether it succeeded or failed.

#### Scenario: A request finishes

- **WHEN** a request that used a database session finishes successfully
- **THEN** its session is closed and returned to the pool

#### Scenario: A request fails

- **WHEN** a request that used a database session fails
- **THEN** its session is still closed when the request ends

### Requirement: A failed request leaves no open transaction

The service SHALL roll back the transaction of a request that fails, so that no partial
change survives and no lock is held after the request ends.

#### Scenario: A request fails after changing data

- **WHEN** a request changes data and then fails before it completes
- **THEN** the change is rolled back and no transaction stays open

### Requirement: The schema changes only through migrations

The service SHALL apply every change of the database schema through a migration, and SHALL
NOT create or alter tables when the application starts.

#### Scenario: The application starts against an empty database

- **WHEN** the service starts against a database without the project tables
- **THEN** the startup creates no table and the schema stays unchanged

#### Scenario: The migrations are applied

- **WHEN** the migration command runs against a database behind the latest revision
- **THEN** the schema reaches the revision the models describe

### Requirement: Every database operation of a request is bounded in time

The service SHALL bound the wait on each database operation a request performs: connecting to
the database, acquiring a pooled connection, and executing every statement. When one of these
bounds is exceeded the request SHALL fail instead of remaining open, and the failure SHALL be
the published `503` / `service_unavailable` answer, whatever the reason the database did not
answer in time.

#### Scenario: A statement does not complete within the bound

- **WHEN** the database accepts the connection but a statement of the request does not
  complete within the statement bound
- **THEN** the statement is cancelled, and the request answers HTTP 503 with the
  `service_unavailable` envelope rather than staying open

#### Scenario: A pooled connection cannot be acquired within the bound

- **WHEN** no pooled connection is free within the acquisition bound
- **THEN** the request answers HTTP 503 with the `service_unavailable` envelope rather
  than queueing indefinitely

#### Scenario: The database answers within the bound

- **WHEN** the database answers every database operation of the request within its bound
- **THEN** the request succeeds and its answer carries no trace of the bound

#### Scenario: The failure leaves nothing open

- **WHEN** a request fails because a database bound was exceeded
- **THEN** its session is rolled back and closed, and no transaction or cancelled
  statement survives the request

#### Scenario: The statement bound does not outlive the transaction

- **WHEN** a transaction that hit the statement bound ends and later work reuses the pooled
  connection
- **THEN** the bound applies only inside the transaction where it was set and does not
  constrain that later work with a leftover setting
