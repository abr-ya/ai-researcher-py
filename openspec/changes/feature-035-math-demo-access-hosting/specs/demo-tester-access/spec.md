# Spec Delta

## Purpose

Individual temporary tester access for the invited demo, held as an application session so the browser never carries the upstream API key and the tester identity is derived server-side.

## ADDED Requirements

### Requirement: Individual temporary tester credentials
The service SHALL store demo testers as individual records with a hashed secret only, an optional expiry, and a revocation mark, provisioned and revoked by an operator command rather than self-service, and SHALL never store or log a plaintext tester secret. An unset expiry means the tester stays valid until manually revoked.

#### Scenario: Operator provisions a tester
- **WHEN** the operator runs the documented provisioning command with a username, with or without a lifetime
- **THEN** the tester exists with a stored secret hash and the chosen expiry, and the command prints the one-time generated secret for delivery to the tester

#### Scenario: Revoked or expired tester cannot sign in
- **WHEN** a tester whose record is revoked, or whose optional expiry has passed, submits credentials
- **THEN** the session route refuses sign-in with the published error envelope and sets no cookie

### Requirement: Application session for the demo
The service SHALL verify tester credentials at a demo session route and, on success, set a signed HttpOnly `SameSite` cookie whose contents carry no secret, and SHALL derive the tester identity from that verified session on every demo route, never from a browser-supplied user identifier or an `X-API-Key` header.

#### Scenario: Successful sign-in
- **WHEN** a valid username and secret are posted to the demo session route
- **THEN** the response sets an HttpOnly signed cookie and the tester identity becomes available to demo routes server-side

#### Scenario: Wrong credentials
- **WHEN** an unknown username or a wrong secret is posted to the demo session route
- **THEN** the response is the published `401` error envelope and no cookie is set

#### Scenario: Sign-out
- **WHEN** a signed-in tester requests sign-out
- **THEN** the session cookie is cleared and further demo route calls are refused

### Requirement: Demo routes require a verified session
Demo API routes SHALL accept only requests whose session cookie verifies against a current, non-revoked tester record, and SHALL reject every other request with the published `401` error envelope and no secret or stack trace in the body.

#### Scenario: Missing or forged cookie
- **WHEN** a demo route is called without a cookie or with a cookie that fails signature or tester verification
- **THEN** the response is the published `401` error envelope

#### Scenario: Session revocation takes effect immediately
- **WHEN** a tester is revoked after signing in and then calls a demo route
- **THEN** the request is refused because the tester record is rechecked on every request

### Requirement: Per-tester suspension
The service SHALL support suspending an individual tester without revoking their access: a suspended tester SHALL still be able to sign in and open the demo page, demo routes beyond the session SHALL answer with a safe suspended notice instead of executing, and reactivation SHALL restore normal behavior immediately.

#### Scenario: Suspended tester can still open the page
- **WHEN** a suspended tester signs in and requests the demo page
- **THEN** the session route and the page behave as for an active tester

#### Scenario: Protected routes answer with a suspended notice
- **WHEN** a suspended tester calls a demo route beyond the session
- **THEN** the route returns the documented suspended notice without executing any protected behavior and without changing the published error-contract status codes

#### Scenario: Reactivation restores testing
- **WHEN** the operator reactivates a suspended tester and the tester calls the route again
- **THEN** the route executes normally because the tester row is rechecked on every request
