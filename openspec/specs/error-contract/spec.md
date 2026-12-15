# error-contract Specification

## Purpose
Defines the one JSON shape of a failed request and the mapping from a status code to a stable
machine-readable code, so that a client can parse every failure the same way and no internal
detail or secret reaches it.

## Requirements

### Requirement: One error envelope

Every failed answer of the service SHALL be a JSON object with an `error` member that holds a
`code`, a `message` and, when the failure has field-level reasons, a `details` array. A
successful answer SHALL NOT carry the envelope.

#### Scenario: A record is missing

- **WHEN** a client requests a research record that does not exist
- **THEN** the service answers HTTP 404 with `error.code` equal to `not_found` and
  `error.message` equal to the fixed sentence for a missing record

#### Scenario: A route is missing

- **WHEN** a client requests a path the service does not serve
- **THEN** the service answers HTTP 404 with the same envelope shape and `error.code` equal to
  `not_found`

#### Scenario: A record is deleted

- **WHEN** a delete succeeds
- **THEN** the service answers HTTP 204 and carries no body and no envelope

### Requirement: Status codes map to stable codes

The service SHALL answer HTTP 400 with `bad_request`, 401 with `unauthorized`, 404 with
`not_found`, 422 with `validation_error`, 500 with `internal_error` and 503 with
`service_unavailable`. A status without a dedicated code SHALL answer `http_error`.

#### Scenario: The API key is missing or wrong

- **WHEN** a client calls the versioned API without a valid key
- **THEN** the service answers HTTP 401 with `error.code` equal to `unauthorized`

#### Scenario: The body is not valid JSON

- **WHEN** a client sends a body that cannot be parsed as JSON
- **THEN** the service answers HTTP 400 with `error.code` equal to `bad_request`

#### Scenario: The body breaks the schema

- **WHEN** a client sends a valid JSON body whose values fail validation
- **THEN** the service answers HTTP 422 with `error.code` equal to `validation_error`

#### Scenario: The request fails unexpectedly

- **WHEN** the service hits an unexpected exception while serving a request
- **THEN** the service answers HTTP 500 with `error.code` equal to `internal_error`

#### Scenario: The database cannot be reached

- **WHEN** the service cannot reach the database while serving a request
- **THEN** the service answers HTTP 503 with `error.code` equal to `service_unavailable`

#### Scenario: The database does not answer in time

- **WHEN** the database is reachable but does not finish the request's database work
  within the time bound of the request
- **THEN** the service answers HTTP 503 with `error.code` equal to
  `service_unavailable` and its fixed sentence, not a timeout detail

### Requirement: Validation details name the fields

A `422` answer SHALL include one `details` entry per violation, each with a `field` and a
`message`. The field SHALL be the path of the invalid value without the request-body prefix,
and the entry SHALL NOT include the received value.

#### Scenario: One field is blank

- **WHEN** a create request carries a blank title
- **THEN** the `422` answer holds a detail whose `field` is `title`, whose `message` explains
  the violation, and which carries no received value

#### Scenario: Several fields are blank

- **WHEN** a create request carries a blank title and a blank task
- **THEN** the `422` answer holds one detail per field

### Requirement: Errors carry no internals

An error answer SHALL NOT contain a stack trace, an exception class or message, a SQL
statement, a connection string, a host name, a file path, an API key or any other secret. The
`message` of an `internal_error` and of a `service_unavailable` SHALL be a fixed sentence.

#### Scenario: An unexpected failure is answered

- **WHEN** the service answers HTTP 500
- **THEN** the body holds only the fixed sentence and the code, while the traceback is logged
  on the server

#### Scenario: The database is unavailable

- **WHEN** the service answers HTTP 503 because the database cannot be reached
- **THEN** the body holds no driver message, host name or connection string

### Requirement: The readiness answer keeps its status body

The readiness endpoint SHALL keep answering its documented `status` / `database` body,
including on HTTP 503, and SHALL NOT use the error envelope of this capability.

#### Scenario: The database is not reachable

- **WHEN** a client requests readiness and the database cannot be reached
- **THEN** the answer is HTTP 503 with the readiness body, not an `error` envelope
