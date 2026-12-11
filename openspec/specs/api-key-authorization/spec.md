# api-key-authorization Specification

## Purpose

Defines who may call the versioned API of the service: which requests must carry the API key,
how a missing or wrong key is answered, which endpoints stay open, and the rule that the key
never leaves the configuration it was given in.

## Requirements

### Requirement: Versioned endpoints require an API key

The service SHALL answer a request to the versioned API only when the request carries the
configured API key in the `X-API-Key` header.

#### Scenario: The correct key is sent

- **WHEN** a client sends the configured key in the `X-API-Key` header
- **THEN** the service handles the request as if authorization did not exist

#### Scenario: The key is compared exactly

- **WHEN** a client sends a value that differs from the configured key in any character, its length or its case
- **THEN** the service rejects the request

### Requirement: A missing or wrong key is rejected

The service SHALL answer a request without the key, or with a key that does not match, with
HTTP 401 and SHALL NOT perform the requested operation.

#### Scenario: The header is missing

- **WHEN** a client calls a versioned endpoint without the `X-API-Key` header
- **THEN** the service answers HTTP 401 and no record is created, read or deleted

#### Scenario: The key is wrong

- **WHEN** a client calls a versioned endpoint with a key that differs from the configured one
- **THEN** the service answers HTTP 401 and no record is created, read or deleted

### Requirement: No key is accepted when none is configured

The service SHALL reject every request to the versioned API when no API key is configured,
instead of treating an empty configuration as permission.

#### Scenario: The configuration holds no key

- **WHEN** the service runs with an empty API key configuration
- **THEN** every request to the versioned API answers HTTP 401, including a request with an empty `X-API-Key` header

### Requirement: Health endpoints stay open

The liveness and readiness endpoints SHALL answer without an API key, so that an operator or
a load balancer can probe the service before any credential is configured.

#### Scenario: A health endpoint is called without a key

- **WHEN** a client calls the liveness or the readiness endpoint without the `X-API-Key` header
- **THEN** the service answers the health endpoint instead of HTTP 401

#### Scenario: The readiness answer still depends on the database

- **WHEN** a client calls the readiness endpoint without a key while the database is unreachable
- **THEN** the service answers HTTP 503, not HTTP 401

### Requirement: The key never leaves the configuration

The service SHALL NOT write the configured key, the received header or any fragment of either
into a response body, an error message or a log line.

#### Scenario: A rejected request is inspected

- **WHEN** a request is rejected for a missing or wrong key
- **THEN** the response contains no part of the configured key and no part of the received value

#### Scenario: The logs are inspected

- **WHEN** the service logs a request it rejected
- **THEN** no log line contains the configured key or the received header value
