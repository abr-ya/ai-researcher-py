# Spec Delta

## ADDED Requirements

### Requirement: Every database call of a request is bounded in time

The service SHALL bound the wall-clock time each request may spend on database work:
connecting, acquiring a pooled connection and executing a statement. When a bound is
exceeded the request SHALL fail instead of remaining open, and the failure SHALL be the
published `503` / `service_unavailable` answer, whatever the reason the database did not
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

- **WHEN** the database answers each statement of the request within the bound
- **THEN** the request succeeds and its answer carries no trace of the bound

#### Scenario: The failure leaves nothing open

- **WHEN** a request fails because a database bound was exceeded
- **THEN** its session is rolled back and closed, and no transaction or cancelled
  statement survives the request
