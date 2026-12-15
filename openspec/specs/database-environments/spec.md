# database-environments Specification

## Purpose

Defines which long-lived databases the project keeps — development and production — and
the rules that keep them apart: separation of data, separation of credentials, and the
order in which schema migrations reach each of them.

## Requirements

### Requirement: Development and production databases are distinct

The project SHALL keep a development database that is a separate branch of the production
database's project, so that data written through one environment's connection string is
never visible through the other's.

#### Scenario: A development write stays out of production

- **WHEN** a research record is created while the service is configured with the development connection string
- **THEN** the production database does not contain that record

#### Scenario: A production write stays out of development

- **WHEN** a research record is created while the service is configured with the production connection string
- **THEN** the development database does not contain that record

### Requirement: Each credential opens only its own database

The development connection string and the production connection string SHALL carry
different passwords, so that neither environment's credential can be used to open the
other environment's database.

#### Scenario: The development password does not open production

- **WHEN** a connection to the production endpoint is attempted with the development connection string's password
- **THEN** authentication fails and no data is returned

#### Scenario: The production password does not open development

- **WHEN** a connection to the development endpoint is attempted with the production connection string's password
- **THEN** authentication fails and no data is returned

### Requirement: Migrations reach production only after development

Every schema migration SHALL be applied to the development database and verified there
before it is applied to the production database, and the release procedure SHALL name
this order explicitly.

#### Scenario: A new migration is exercised in development first

- **WHEN** a change adds a migration and the verification of the change runs
- **THEN** the migration is applied to the development database and verified there, and the production database still runs the previous revision until the release

#### Scenario: The release applies what development already verified

- **WHEN** a release is performed on the production host
- **THEN** the release step applies the same migrations that were already verified on the development database

### Requirement: Development configuration names the development database

The development environment of the service SHALL be configured with the development
connection string only; the production connection string SHALL NOT be used to run the
service locally.

#### Scenario: The local environment file names the development branch

- **WHEN** the local environment file of a development workstation is inspected
- **THEN** its database URL names the development database, not the production one

#### Scenario: A developer runs the service locally

- **WHEN** the service is started from a development checkout with the local environment file applied
- **THEN** it connects to the development database and its writes are observable there
