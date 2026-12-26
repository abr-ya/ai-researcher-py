# Demo Model Interaction Specification

## Purpose

This capability proves the invited demo's real provider and persistence path through one bounded server-defined question while attributing every admitted attempt to the verified tester.

## Requirements

### Requirement: Fixed demo model action is gated and authenticated

The service SHALL expose `POST /api/demo/v1/model-smoke` as the only operation that starts technical model work. It SHALL require the existing upstream API key and a current active demo tester session, accept no learner prompt, and remain disabled by default.

#### Scenario: An active tester starts the fixed question
- **WHEN** an active tester calls the action through the same-origin demo gateway with an empty JSON object
- **THEN** the service uses its server-defined fixed question and returns a bounded real model result without accepting a question or tester ID from the browser

#### Scenario: The feature is disabled
- **WHEN** the action is called while the demo model smoke feature flag is off
- **THEN** it answers the published 404 error envelope before starting a provider call or recording an attempt

#### Scenario: Authentication is missing or revoked
- **WHEN** the action lacks the upstream key, lacks a valid tester cookie, or the tester has been revoked or expired
- **THEN** it follows the existing demo authentication refusal and starts no provider call or interaction

#### Scenario: Tester is suspended
- **WHEN** a signed-in suspended tester calls the action
- **THEN** it returns the existing suspended notice without starting a provider call or interaction

#### Scenario: Cross-origin mutation
- **WHEN** a browser-originated action has a missing or untrusted Origin
- **THEN** it is refused before a provider call or interaction, while the documented local development origin can be configured explicitly

### Requirement: Model work has a durable bounded budget

The service SHALL bound admitted model attempts by a per-tester and global lifetime cap, a finite provider deadline, a positive output-token cap and a concurrency limit. Every admitted attempt, including a failed provider attempt, SHALL consume budget; a refused request SHALL consume none.

#### Scenario: History while disabled
- **WHEN** an active tester reads history while the feature flag is off
- **THEN** the route answers the published 404 envelope and exposes no prior records

#### Scenario: Tester or global cap is exhausted
- **WHEN** an active tester has used the configured per-tester cap or the global cap has been reached
- **THEN** the action answers 429 with the existing error envelope and starts no provider call

#### Scenario: Concurrency limit is reached
- **WHEN** the configured number of model calls is already in flight
- **THEN** the action refuses or waits within a finite bound and never starts an extra provider call

#### Scenario: Provider is unavailable or times out
- **WHEN** an admitted attempt reaches a provider timeout or safe provider failure
- **THEN** the action answers a fixed safe failure, performs no automatic retry and retains a failed attempt without raw provider text

#### Scenario: Persistence is unavailable before admission
- **WHEN** the service cannot reserve a durable attempt or confirm the budget
- **THEN** it answers the published 503 envelope without starting a provider call

### Requirement: Interaction records use verified tester identity

The service SHALL persist each admitted attempt under the tester ID resolved from the verified session, with a fixed question ID, UTC time, success/failure outcome, a bounded answer only on success and provider-reported input/output usage when available. It SHALL NOT persist credentials, cookies, learner prompts or raw provider errors.

#### Scenario: Successful call has reported usage
- **WHEN** the provider returns a usable bounded answer and both token counts
- **THEN** the success record and response contain that answer and the reported counts under the authenticated tester ID

#### Scenario: Usage is absent
- **WHEN** the provider returns a usable answer without one or both token counts
- **THEN** each missing count is represented as null in the record and response, not zero or an estimate

#### Scenario: Provider failure is recorded safely
- **WHEN** an admitted call fails after provider work starts
- **THEN** the record has a failed outcome and no answer, raw upstream payload or credential

### Requirement: Tester can read only their bounded history

The service SHALL expose `GET /api/demo/v1/model-smoke` for an active tester. It SHALL return the server-defined fixed question, only that tester's recent records newest first, own attempt and reported-usage totals, with no arbitrary owner selector or unbounded response.

#### Scenario: Two testers have records
- **WHEN** tester A and tester B have each made a call and A reads history
- **THEN** A receives only A's records and total; B's answer, usage and record identifiers are absent

#### Scenario: Revoked or suspended tester reads history
- **WHEN** a revoked tester or signed-in suspended tester reads history
- **THEN** the route applies the existing demo authentication refusal or suspended notice and exposes no records

#### Scenario: No records exist
- **WHEN** an active tester has made no attempts
- **THEN** the route returns the fixed question, an empty items array, total zero and unknown usage totals

### Requirement: Demo interaction responses and observations are safe

A successful action SHALL return a single interaction object with ID, fixed question ID, bounded answer, outcome, nullable usage and UTC time. History SHALL include fixed_question, items, total and usage_totals fields, preserving unknown usage as unknown. All responses SHALL be non-cacheable; logs and metrics SHALL omit prompts, answers, tester secrets and provider payloads.

#### Scenario: Successful response
- **WHEN** an admitted provider call and record commit succeed
- **THEN** `POST` answers 200 with `{"interaction":{...}}` and no upstream key, cookie or raw provider metadata

#### Scenario: Final record update is unavailable
- **WHEN** a provider call finishes but the service cannot commit its result
- **THEN** the action answers a fixed safe failure, consumes its already admitted budget and never returns an unrecorded answer

#### Scenario: Model output is unusable or over the answer limit
- **WHEN** the provider returns empty or over-limit content
- **THEN** the action answers a fixed safe failure and retains a failed attempt without storing or returning that content

#### Scenario: Logs are inspected
- **WHEN** a tester makes successful and failed calls
- **THEN** log records contain only bounded safe outcome, duration, attempt and usage counters, with no answer text, fixed prompt, credential or raw provider error

### Requirement: Existing service contracts remain independent

The fixed demo action SHALL reuse the provider-neutral generation boundary and the existing demo gateway without changing public Research or Movie endpoints, their error bodies, or the demo sign-in contract.

#### Scenario: The demo feature is disabled
- **WHEN** the application starts without model credentials or with the demo smoke flag off
- **THEN** health, Research, Movie and tester sign-in retain their documented behavior

#### Scenario: Demo model call fails
- **WHEN** the provider fails during the fixed action
- **THEN** existing Research and Movie requests and the tester session routes remain available
