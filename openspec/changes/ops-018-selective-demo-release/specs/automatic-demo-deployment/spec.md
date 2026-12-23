# Spec Delta

## Purpose

Defines how a verified `master` update selects which components (API, demo client) are
released automatically, in what order combined releases run, and which verification,
rollback and reporting guarantees each component's release carries.

## ADDED Requirements

### Requirement: Release targets are selected from per-component deployed state

The release SHALL determine its targets from the changes since each component's last
successfully deployed revision — not merely from the latest push — covering all relevant
build inputs and shared dependencies. A documentation-only update SHALL deploy nothing. On
unknown ancestry or missing release state the selection SHALL fail closed and require
reconciliation or a reviewed full release, and a failed or skipped release SHALL NOT hide
pending changes from a later selection.

#### Scenario: A frontend-only update deploys only the demo

- **WHEN** a verified `master` update changes only demo sources, the client lockfile or
  frontend build inputs
- **THEN** the demo is released and the API is not built or deployed

#### Scenario: A backend-only compatible update deploys only the API

- **WHEN** a verified `master` update changes only Python/API runtime inputs and is
  compatible with the deployed demo
- **THEN** the API is released and the demo is left untouched

#### Scenario: A documentation-only update deploys nothing

- **WHEN** a verified `master` update changes only documentation
- **THEN** no component is deployed

#### Scenario: Unknown ancestry or missing state fails closed

- **WHEN** the selection cannot establish the changes since a component's last deployed
  revision
- **THEN** the release fails closed and requires reconciliation or a reviewed full
  release instead of guessing

#### Scenario: A failed release does not hide pending changes

- **WHEN** a previous release failed or was skipped with changes still pending
- **THEN** a later selection still detects those pending changes and includes them in its
  targets

### Requirement: Combined releases are ordered and serialized

A combined release SHALL deploy and verify the API first, then verify demo compatibility
and publish the demo. Production releases SHALL be serialized without cancelling an
in-progress host transaction, and a stale release SHALL be rejected in favor of newer
state. Database migrations SHALL NOT be reversed automatically.

#### Scenario: The API fails before the demo switches

- **WHEN** the API stage of a combined release fails
- **THEN** the demo is not switched and the previously served demo remains active

#### Scenario: The demo fails after the API switched

- **WHEN** the demo stage of a combined release fails after a successful API release
- **THEN** the previous demo pointer is restored and the API is kept only if compatible
  with the restored demo

#### Scenario: Overlapping releases serialize

- **WHEN** a newer release becomes eligible while another production release is in
  progress
- **THEN** the in-progress release is not cancelled and the newer release waits for the
  serialized production path

#### Scenario: A stale release is rejected

- **WHEN** a release request targets a revision superseded by newer deployed state
- **THEN** the request is rejected rather than overwriting the newer state

### Requirement: An automatic demo release is verified and rolled back per component

Every automatic demo release SHALL verify over HTTPS that the login page is reachable, the
served revision matches the released SHA, referenced assets resolve, and the protected
gateway rejects unauthorized requests. A frontend-only failure or rollback SHALL restore
the prior frontend without touching the API service or the database. A failed release
SHALL NOT leave an unverified demo active.

#### Scenario: A verified frontend-only release succeeds

- **WHEN** a frontend-only release publishes and its HTTPS checks pass
- **THEN** the release is reported as successful with the served revision and neither the
  API service nor the database changed

#### Scenario: A failed smoke restores the prior frontend

- **WHEN** a demo release's HTTPS verification fails within its bound
- **THEN** the previously served frontend is restored, the failure is reported, and no
  unverified demo remains active

#### Scenario: The protected gateway is checked as part of the smoke

- **WHEN** the release verification calls the demo API prefix without authorization
- **THEN** the gateway rejects the request and the release counts that rejection as the
  expected result

### Requirement: Selective releases are reported and operational readiness is proven

Each release run SHALL report both components' revisions and outcomes separately, and a
reviewed manual redeploy option SHALL remain available for either component. Before the
selective release path is declared operationally verified, the operator SHALL record an
authorized real release and isolated failure-recovery checks on disposable infrastructure,
together with a staging cleanup and retention policy.

#### Scenario: A selective release reports both components

- **WHEN** a selective release run finishes, successfully or not
- **THEN** the run summary records each component's requested revision, its outcome and
  its completed stages separately

#### Scenario: Recovery behavior is proven before the path is declared verified

- **WHEN** the selective release path is exercised with simulated failures on disposable
  infrastructure
- **THEN** the recorded evidence shows the prior frontend restored, the API and database
  untouched for frontend-only failures, and any unverified case recorded as a limit
