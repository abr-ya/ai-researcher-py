# Spec Delta

## Purpose

Individual temporary tester access for the invited demo, held as an application session so the browser never carries the upstream API key and the tester identity is derived server-side.

## ADDED Requirements

### Requirement: Individual temporary tester credentials
The service SHALL store demo testers as individual records with a stored plaintext secret that is never logged, an optional expiry, a suspension mark and a revocation mark, provisioned and reissued by an operator command rather than self-service. The secret SHALL be a short generated value of 8 random characters. An unset expiry means the tester stays valid until manually revoked.

#### Scenario: Operator provisions a tester
- **WHEN** the operator runs the documented provisioning command with a username, with or without a lifetime
- **THEN** the tester exists with a stored plaintext secret and the chosen expiry, and the command prints the one-time generated key for delivery to the tester

#### Scenario: Revoked or expired tester cannot sign in
- **WHEN** a tester whose record is revoked, or whose optional expiry has passed, submits credentials
- **THEN** the session route refuses sign-in with the published error envelope and sets no cookie

#### Scenario: Operator re-shows or replaces a secret
- **WHEN** the operator runs the documented show or reissue command for an existing tester
- **THEN** `show` prints the stored key, and `reissue` replaces it with a newly generated one printed once so the previous key stops authenticating immediately

### Requirement: Demo session sign-in sets a tester cookie
The service SHALL expose `POST /api/demo/v1/session` accepting a strict JSON body with `username` and `secret` only and verify the credentials. On success it SHALL answer `200` with `{"username", "status"}` and a signed HttpOnly, Secure, SameSite=Lax cookie named `demo_session` (Path `/`, finite lifetime, no secret). Unknown, wrong, revoked or expired credentials SHALL answer `401` with message `Invalid demo credentials` and set no cookie.

#### Scenario: Successful sign-in
- **WHEN** a valid active username and secret are posted to the session route
- **THEN** the response sets the signed cookie and reports the active status

#### Scenario: Suspended tester can still sign in
- **WHEN** a suspended tester submits valid credentials
- **THEN** the session route accepts the sign-in and reports the suspended status

#### Scenario: Wrong, revoked or expired credentials
- **WHEN** an unknown username, a wrong secret, a revoked tester or an expired tester is posted
- **THEN** the response is the published `401` envelope with `Invalid demo credentials` and no cookie is set

#### Scenario: Invalid body
- **WHEN** the session request body has a missing field, a blank value or an unsupported field
- **THEN** the response is the published `422` validation envelope and no credential check is performed

### Requirement: Repeated failed sign-in is throttled
The service SHALL track failed sign-in attempts per username in the application process and SHALL answer further sign-in attempts for a username with 5 failures within 15 minutes with the same `401` envelope as any other refused sign-in, without revealing that a limit is in effect and without performing a credential check. A successful sign-in for the username and the end of the window SHALL reset the tracking.

#### Scenario: Sixth failed attempt within the window
- **WHEN** a username has 5 failed sign-in attempts within 15 minutes and a sixth attempt arrives inside the same window
- **THEN** the response is the published `401` envelope with `Invalid demo credentials` and no cookie is set

#### Scenario: The window passes
- **WHEN** the 15-minute window has passed since the last failed attempt for a username
- **THEN** sign-in attempts for that username are verified normally again

### Requirement: Every sign-in attempt is logged
The service SHALL write one log record per sign-in attempt carrying the submitted username, the outcome, the source address and the user agent, and SHALL never write the submitted or stored secret to any log.

#### Scenario: Failed attempts are visible
- **WHEN** a sign-in attempt fails
- **THEN** the log record shows the username with the failed outcome and the source address

#### Scenario: Key reuse across devices is visible
- **WHEN** the same tester signs in successfully from different source addresses
- **THEN** each attempt leaves a log record whose outcome and address distinguish the devices

### Requirement: Demo session sign-out clears the cookie
The service SHALL expose `DELETE /api/demo/v1/session`, which SHALL answer `204` with no body and clear the `demo_session` cookie even when no valid session is present.

#### Scenario: Sign-out
- **WHEN** a signed-in tester requests sign-out
- **THEN** the session cookie is cleared and further demo route calls are refused

### Requirement: Demo session state probe
The service SHALL expose `GET /api/demo/v1/session`. A valid active session SHALL answer `200` with the tester username and active status; a suspended session SHALL answer `200` with suspended status and notice `Demo access is suspended`; any invalid session SHALL answer `401` with message `Invalid or missing demo session`.

#### Scenario: Session state probe
- **WHEN** a request with a valid session cookie calls `GET /api/demo/v1/session`
- **THEN** the response is `200` with the tester's username and active status

#### Scenario: Suspended session probe
- **WHEN** a suspended tester calls `GET /api/demo/v1/session` with a valid cookie
- **THEN** the response is `200` with suspended status and the fixed notice `Demo access is suspended`

### Requirement: Demo routes require a verified session
Demo API routes beyond the session route SHALL accept only requests whose session cookie verifies against a current, non-revoked tester record and SHALL reject every other request with the published `401` envelope and message `Invalid or missing demo session`.

#### Scenario: Missing or forged cookie
- **WHEN** a demo route is called without a cookie or with a cookie that fails signature or tester verification
- **THEN** the response is the published `401` error envelope with `Invalid or missing demo session`

#### Scenario: Session revocation takes effect immediately
- **WHEN** a tester is revoked after signing in and then calls a demo route
- **THEN** the request is refused because the tester record is rechecked on every request

### Requirement: Suspended testers receive a safe notice
A suspended tester SHALL reach the page, but every demo route beyond the session SHALL answer `200` with `{"status": "suspended", "notice": "Demo access is suspended"}` without executing, and reactivation SHALL restore normal behavior immediately.

#### Scenario: Suspended tester can still open the page
- **WHEN** a suspended tester signs in and calls the session probe
- **THEN** the session route and the page behave as for an active tester and report the suspended notice

#### Scenario: Protected routes answer with a suspended notice
- **WHEN** a suspended tester calls a demo route beyond the session
- **THEN** the route returns the documented suspended notice without executing any protected behavior

#### Scenario: Reactivation restores testing
- **WHEN** the operator reactivates a suspended tester and the tester calls the route again
- **THEN** the route executes normally because the tester row is rechecked on every request

### Requirement: Empty demo secret fails closed
While `DEMO_SESSION_SECRET` is empty, every `/api/demo/*` route SHALL answer `503` with the fixed `service_unavailable` envelope and the rest of the service SHALL remain available.

#### Scenario: Demo secret is not configured
- **WHEN** the demo session secret is empty and any `/api/demo/*` route is called
- **THEN** the route answers `503` with the fixed `service_unavailable` envelope and the rest of the service remains available
