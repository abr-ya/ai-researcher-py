# math-tutor-demo-access Specification

## Purpose

Defines how an invited demo tester uses Math Tutor sessions through the protected same-origin demo API while retaining independent session authorization and bounded access.

## Requirements

### Requirement: Demo testers use the same Math Tutor session flow
The service SHALL expose create, read, and message operations at `/api/demo/v1/math-tutor/sessions`, `/api/demo/v1/math-tutor/sessions/{id}`, and `/api/demo/v1/math-tutor/sessions/{id}/messages`. They SHALL use the direct Math Tutor request and response schemas, statuses, and session behavior, including the fixed question fallback, while `MATH_TUTOR_ENABLED` gates all three operations.

#### Scenario: Tester completes the API flow
- **WHEN** an active tester with a verified cookie creates an exercise, reads it, and submits a revisioned step, hint, or question through the demo gateway
- **THEN** the operations return the same safe snapshots and feedback semantics as the direct API, with a creation-only `session_token`

#### Scenario: Product is disabled
- **WHEN** a verified tester requests a demo Math operation while `MATH_TUTOR_ENABLED` is false
- **THEN** the service answers the fixed 404 error envelope without changing a session

### Requirement: Demo sessions are bound to a verified tester
Every demo Math operation SHALL require the upstream API key and a verified current demo tester session. The service SHALL derive the owner from the tester record's stable ID, bind new sessions to that owner and the demo audience, and require the independent `X-Math-Session-Token` for reads and messages. A missing or wrong token, foreign tester, or wrong audience SHALL receive the same 404 response.

#### Scenario: Two testers cannot share a session
- **WHEN** tester B presents tester A's session ID and correct Math token
- **THEN** the read or message operation answers 404 without revealing the session or changing it

#### Scenario: Direct and demo audiences cannot cross
- **WHEN** a valid Math token and ID from one audience are presented to the other audience
- **THEN** the operation answers 404

#### Scenario: Gateway or cookie bypass fails
- **WHEN** a demo Math operation is called without the upstream key or without a valid current tester cookie, including after tester revocation or expiry
- **THEN** the existing authentication contract refuses it with a safe error and no product action

### Requirement: Suspended testers receive the demo notice
A suspended tester with a valid session SHALL receive `200` with the existing `{"status":"suspended","notice":"Demo access is suspended"}` body from every demo Math operation without creating, reading, or mutating a Math session. Reactivation SHALL restore access on the next verified request.

#### Scenario: Suspension blocks a message
- **WHEN** a suspended tester submits a valid message to a session they own
- **THEN** the service returns the suspended notice and leaves the session revision and message budget unchanged

### Requirement: Demo session creation is bounded per tester
A tester SHALL retain at most three unexpired demo Math sessions at a time. A fourth creation SHALL return 429 without creating a session; expiry SHALL free a slot. The existing global capacity and per-session message limit SHALL still apply. Concurrent creations SHALL obey the per-tester cap atomically.

#### Scenario: Fourth active session is refused
- **WHEN** an active tester has three retained unexpired demo sessions and creates another
- **THEN** the service answers 429 and the tester still owns only three sessions

#### Scenario: Concurrent admissions stay within quota
- **WHEN** one tester concurrently requests more sessions than their remaining slots
- **THEN** no more than three unexpired demo sessions are admitted for that tester

### Requirement: Cookie-authenticated mutations check exact Origin
Demo Math creation and message operations SHALL accept an `Origin` only when it exactly matches the configured allowed demo origin; a missing, blank, or different `Origin` SHALL answer a safe 400 error without product action. The allowed origin SHALL be explicitly configured for hosted or local development use, with no wildcard CORS.

#### Scenario: Foreign or missing Origin is refused
- **WHEN** a valid tester calls a demo Math mutation with no `Origin` or an untrusted `Origin`
- **THEN** the service answers 400 and creates no session or consumes no message

#### Scenario: Configured local development Origin works
- **WHEN** a valid tester calls a demo Math mutation with the exact configured local development `Origin`
- **THEN** Origin validation permits the normal product operation

### Requirement: Demo Math responses remain private
Every demo Math response, including suspended notices and errors, SHALL carry `Cache-Control: no-store`. Responses and logs SHALL not expose the upstream key, Math token after creation, token hash, private root, raw question, or another tester's data.

#### Scenario: Success and failure are non-cacheable
- **WHEN** a tester receives a successful session response, suspended notice, authentication error, Origin error, or quota error
- **THEN** the response has `Cache-Control: no-store` and only the documented safe body
