# Spec Delta

## MODIFIED Requirements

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
