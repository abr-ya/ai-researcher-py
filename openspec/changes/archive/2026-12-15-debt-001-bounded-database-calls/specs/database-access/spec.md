# Spec Delta

## ADDED Requirements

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
