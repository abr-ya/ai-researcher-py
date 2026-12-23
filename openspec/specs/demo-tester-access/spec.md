# Demo Tester Access Specification

## Purpose

Individual temporary tester access for the invited demo, held as an application session so the browser never carries the upstream API key and the tester identity is derived server-side.

## Requirements

### Requirement: Individual temporary tester credentials
The service SHALL store demo testers as individual records with a stored plaintext secret that is never logged, a mandatory access period, a suspension mark and a revocation mark, provisioned and reissued by an operator command rather than self-service. The secret SHALL be a short generated value of 8 random characters. Every tester SHALL have an expiry: provisioning applies a default of 14 days unless the operator overrides it with a lifetime option, and no unlimited access period exists.

#### Scenario: Operator provisions a tester
- **WHEN** the operator runs the documented provisioning command with a username, with or without an explicit lifetime
- **THEN** the tester exists with a stored plaintext secret and an access period of the chosen lifetime or the 14-day default, and the command prints the one-time generated key for delivery to the tester

#### Scenario: Revoked or expired tester cannot sign in
- **WHEN** a tester whose record is revoked, or whose access period has passed, submits credentials
- **THEN** the session route refuses sign-in with the published error envelope and sets no cookie

#### Scenario: Operator re-shows or replaces a secret
- **WHEN** the operator runs the documented show or reissue command for an existing tester
- **THEN** `show` prints the stored key, and `reissue` replaces it with a newly generated one printed once so the previous key stops authenticating immediately

#### Scenario: Operator renews an expired access period
- **WHEN** the operator runs the reissue command for an expired tester, with or without an explicit lifetime
- **THEN** the access period starts anew from the current moment for the chosen or default lifetime, the new key is printed, and the previous key stops authenticating

#### Scenario: Reissue refuses a revoked tester and ignores suspension
- **WHEN** the operator runs the reissue command for a revoked or suspended tester
- **THEN** the command refuses a revoked tester with the documented error, and for a suspended tester it replaces the key and the access period while the suspension remains in force until activation

### Requirement: Demo session sign-in sets a tester cookie
The service SHALL expose `POST /api/demo/v1/session` accepting a strict JSON body with `username` and `secret` only. On successful verification it SHALL answer `200` with `{"username", "status"}` and a signed HttpOnly, Secure, SameSite=Lax cookie named `demo_session` (Path `/`, finite lifetime, no secret). Every refused sign-in SHALL answer the published `401` envelope and set no cookie.

#### Scenario: Successful sign-in
- **WHEN** a valid active username and secret are posted to the session route
- **THEN** the response sets the signed cookie and reports the active status

#### Scenario: Suspended tester can still sign in
- **WHEN** a suspended tester submits valid credentials
- **THEN** the session route accepts the sign-in and reports the suspended status

#### Scenario: Wrong, unknown or revoked credentials
- **WHEN** an unknown username, a wrong secret or a revoked tester is posted
- **THEN** the response is the published `401` envelope with `Invalid demo credentials` and no cookie is set

#### Scenario: Expired tester with a correct key
- **WHEN** a tester whose access period has passed posts the correct secret
- **THEN** the response is the published `401` envelope with the fixed message `Demo access period has expired` and no cookie is set

#### Scenario: Invalid body
- **WHEN** the session request body has a missing field, a blank value or an unsupported field
- **THEN** the response is the published `422` validation envelope and no credential check is performed

### Requirement: Repeated failed sign-in is throttled
The service SHALL count consecutive failed sign-in attempts per normalized username in a bounded in-process store, and on the fifth consecutive failure SHALL block that username for 15 minutes from that failure. Blocked attempts answer the same `401` envelope as any other refused sign-in, without a credential check and without extending the block. A successful sign-in and the end of the block SHALL reset the counting; a distinguishable expired refusal SHALL not count as a failure.

#### Scenario: Fifth consecutive failure blocks the username
- **WHEN** a username fails sign-in 5 times in a row and a sixth attempt arrives within 15 minutes of the fifth failure
- **THEN** the response is the published `401` envelope with `Invalid demo credentials` and no cookie is set

#### Scenario: The block passes
- **WHEN** 15 minutes have passed since the fifth consecutive failure
- **THEN** sign-in attempts for that username are verified normally again

#### Scenario: The block does not extend itself
- **WHEN** further attempts arrive while the username is blocked
- **THEN** each answers the published `401` envelope and the block still ends 15 minutes after the fifth failure

#### Scenario: The store stays bounded
- **WHEN** many distinct usernames fail sign-in
- **THEN** entries whose block has ended are dropped on every check and the least recently used entries are evicted at a fixed size cap, and the bucket key uses the same normalization as the stored username

### Requirement: Every credential sign-in attempt is logged
The service SHALL write one log record per sign-in attempt that reaches credential verification, carrying the normalized username, the outcome, the address from the gateway-set `X-Real-IP`, and a truncated user agent. Each record SHALL be a single sanitized line, and neither the submitted nor the stored secret SHALL ever reach a log.

#### Scenario: Failed attempts are visible
- **WHEN** a sign-in attempt fails credential verification
- **THEN** the log record shows the username with the failed outcome and the source address

#### Scenario: Requests that never verify credentials leave no record
- **WHEN** a request is refused before credential verification — an invalid body or the fail-closed `503` state
- **THEN** no demo sign-in record is written for it

#### Scenario: Log injection is neutralized
- **WHEN** a sign-in attempt carries a username or user agent containing line breaks or control characters
- **THEN** the log record stays a single line with those characters removed and carries no secret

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
