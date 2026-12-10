# research-api Specification

## Purpose

Defines the HTTP contract of a research task: the four endpoints under the versioned prefix,
what a create body must carry, what a response contains, how a page of records is shaped and
ordered, which status codes report a missing record, and the bounds of the pagination
parameters.

## Requirements

### Requirement: Endpoints live under the versioned prefix

The research endpoints SHALL be served under the versioned API prefix and SHALL NOT be
served at the root, so that a later version can be added without moving the current one.

#### Scenario: A client calls the versioned path

- **WHEN** a client requests a research endpoint under the versioned API prefix
- **THEN** the service answers it

#### Scenario: A client calls the research path at the root

- **WHEN** a client requests a research path without the versioned prefix
- **THEN** the service answers HTTP 404

### Requirement: Creating a research

The service SHALL accept a title and a task, store one research record and answer with the
stored record, including the identifier and the timestamps it assigned.

#### Scenario: A valid body is submitted

- **WHEN** a client submits a title and a task
- **THEN** the service answers HTTP 201 with the identifier, the title, the task, the `created` status and both timestamps

#### Scenario: The response is inspected

- **WHEN** the created record is returned
- **THEN** both timestamps are present, carry a time zone and the update timestamp is not earlier than the creation timestamp

### Requirement: A create body is validated before it is stored

The service SHALL reject a create body whose title or task is missing, blank or too long,
and SHALL store nothing in that case.

#### Scenario: The title is blank

- **WHEN** a client submits a title that is empty or whitespace only
- **THEN** the service answers HTTP 422 and stores no record

#### Scenario: The task is missing

- **WHEN** a client submits a body without a task
- **THEN** the service answers HTTP 422 and stores no record

#### Scenario: The title is too long

- **WHEN** a client submits a title longer than 255 characters
- **THEN** the service answers HTTP 422 and stores no record

### Requirement: Listing research in pages

The service SHALL answer with a page of records and the total number of records, sorted from
the newest creation time to the oldest.

#### Scenario: No record exists

- **WHEN** a client requests the list while no record is stored
- **THEN** the service answers HTTP 200 with an empty list and a total of zero

#### Scenario: Several records exist

- **WHEN** a client requests the list while records are stored
- **THEN** the service answers HTTP 200 with the page, the total number of records and the requested page bounds, newest first

#### Scenario: The page is smaller than the result set

- **WHEN** a client requests a page with a limit smaller than the number of stored records
- **THEN** the response carries at most that many items while the total reports every stored record

### Requirement: Pagination parameters are bounded

The service SHALL accept a limit that defaults to 20 and lies between 1 and 100, and an
offset that defaults to 0 and is not negative.

#### Scenario: No pagination parameters are sent

- **WHEN** a client requests the list without pagination parameters
- **THEN** the service answers with a limit of 20 and an offset of 0

#### Scenario: The limit is out of range

- **WHEN** a client requests a limit below 1 or above 100
- **THEN** the service answers HTTP 422 and no page is returned

#### Scenario: The offset is negative

- **WHEN** a client requests a negative offset
- **THEN** the service answers HTTP 422 and no page is returned

### Requirement: Reading one research

The service SHALL return the full record for a known identifier and SHALL report an unknown
identifier as missing.

#### Scenario: The record exists

- **WHEN** a client requests a record by the identifier it was given
- **THEN** the service answers HTTP 200 with the full record

#### Scenario: The record does not exist

- **WHEN** a client requests a record whose identifier is unknown
- **THEN** the service answers HTTP 404

### Requirement: Deleting a research

The service SHALL delete a record by its identifier, answer without a body when the record
existed and report an unknown identifier as missing.

#### Scenario: The record exists

- **WHEN** a client deletes a record by the identifier it was given
- **THEN** the service answers HTTP 204 without a body, and the record is gone

#### Scenario: The record does not exist

- **WHEN** a client deletes a record whose identifier is unknown
- **THEN** the service answers HTTP 404
