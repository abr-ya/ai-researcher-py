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
