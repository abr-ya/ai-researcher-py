# service-health Specification

## Purpose

Defines how a client or an operator learns whether the service is alive and whether it is
ready to accept requests: the two health endpoints, where they live, what they answer and
how the readiness answer depends on the database.

## Requirements

### Requirement: Liveness endpoint

The service SHALL expose a liveness endpoint at the root that answers without touching any
dependency of the service.

#### Scenario: The service is running

- **WHEN** a client requests the liveness endpoint
- **THEN** the service answers HTTP 200 with a body that reports the status as ok

#### Scenario: The database is unreachable

- **WHEN** a client requests the liveness endpoint while the database cannot be reached
- **THEN** the service answers HTTP 200, because the answer does not depend on the
  database

### Requirement: Readiness endpoint

The service SHALL expose a readiness endpoint at the root that probes the configured
database and reports readiness only when that probe succeeds.

#### Scenario: The database accepts a connection

- **WHEN** a client requests the readiness endpoint and the configured database accepts a
  connection
- **THEN** the service answers HTTP 200 with a body that reports the status as ready and
  the database as connected

#### Scenario: The database cannot be reached

- **WHEN** a client requests the readiness endpoint and the configured database cannot be
  reached
- **THEN** the service answers HTTP 503 and does not report readiness

#### Scenario: No database is configured

- **WHEN** a client requests the readiness endpoint and no database connection string is
  configured
- **THEN** the service answers HTTP 503 and does not report readiness

### Requirement: Health endpoints sit outside the versioned API prefix

The health endpoints SHALL be served at the root of the service and SHALL NOT be served
under the versioned API prefix.

#### Scenario: The endpoints are called at the root

- **WHEN** a client requests the liveness endpoint or the readiness endpoint at the root
  path
- **THEN** the service answers them

#### Scenario: The endpoints are called under the versioned prefix

- **WHEN** a client requests the liveness endpoint or the readiness endpoint under the
  versioned API prefix
- **THEN** the service answers HTTP 404

### Requirement: Health endpoints need no API key

The health endpoints SHALL stay reachable without an API key, so that an operator or a
load balancer can probe them.

#### Scenario: A request without an API key reaches the service

- **WHEN** a client requests the liveness endpoint or the readiness endpoint without an API
  key, while the API key protection of the other endpoints is in place
- **THEN** the service answers the health endpoints instead of rejecting the request
