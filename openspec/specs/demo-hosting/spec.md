# Demo Hosting Specification

## Purpose

Versioned HTTPS static hosting of the demo client behind the existing host Nginx, with a same-origin gateway that supplies the upstream API key server-side so no tester browser ever holds it.

## Requirements

### Requirement: Versioned static hosting of the demo page
The built demo client SHALL be published under a versioned host directory outside the repository checkout, named by its full source Git SHA and recording that SHA, with the current version selected by an atomic switch, so a page release neither redeploys the API container nor requires a browser-sent API key.

#### Scenario: Publish a new page version
- **WHEN** the operator runs the documented publish command with a built client from a clean checkout
- **THEN** the assets and their source-SHA manifest land under a new versioned directory and the current-version link switches atomically to it

#### Scenario: Roll back the page
- **WHEN** the operator points the current-version link back to a previous versioned directory
- **THEN** the previously served page is restored without touching the API service or the database

#### Scenario: Page access requires a session
- **WHEN** the demo page location `/demo/` is requested without a demo session cookie
- **THEN** the request is redirected to `/demo/login/` and the protected page is not served

#### Scenario: Sign-in page is reachable without a session
- **WHEN** a client requests `/demo/login/` or a `/demo/assets/` file without a session cookie
- **THEN** the static login page or asset is served so a tester can sign in

### Requirement: Same-origin gateway for demo API routes
The gateway SHALL forward only the allowlisted `/api/demo/` prefix to the application container with a finite timeout, injecting the upstream `X-API-Key` from a host-only file and overriding any client-sent value; the application SHALL additionally require that key on every `/api/demo/*` route in addition to the tester session, while deriving identity only from the session.

#### Scenario: Gateway supplies the key server-side
- **WHEN** a signed-in tester's browser calls a demo API route on the same origin
- **THEN** the gateway forwards the request with the server-side key and the application checks both that key and the tester session

#### Scenario: Client-sent key is ignored
- **WHEN** a request to the demo API prefix carries its own `X-API-Key` value
- **THEN** the gateway overwrites it with the server-side value and no browser-supplied key grants access

#### Scenario: Direct backend call without the key
- **WHEN** the application's demo routes are called directly without the service key
- **THEN** the request is refused with the published `401` error envelope even if a session cookie is present

### Requirement: Gateway bypass resistance
Attempts to reach the application's protected behavior outside the verified session SHALL fail: direct calls without a tester session, injected headers, and cross-origin browser calls SHALL NOT grant demo access.

#### Scenario: Direct backend call without a session
- **WHEN** the application's demo routes are called with the upstream key but without a verified tester session
- **THEN** the request is refused with the published `401` error envelope

#### Scenario: Cross-origin browser call
- **WHEN** a page on another origin makes a credentialed browser call to the demo API prefix
- **THEN** the `SameSite` session cookie is not sent and the request is refused

### Requirement: Publication accepts a verified delivered artifact
The versioned publication path SHALL accept, as an alternative to the operator's local
clean-checkout build, a staging directory produced by the restricted delivery channel and
verified by the host against the requested SHA. Both input paths SHALL produce the same
versioned layout, manifest and atomic `current` switch, and SHALL keep the documented
rollback behavior unchanged.

#### Scenario: A delivered artifact publishes like a local build
- **WHEN** the host publishes from a staging directory delivered and verified through the
  restricted channel
- **THEN** the result is indistinguishable from a publication built locally: the same
  immutable versioned directory named by the full source SHA, the same manifest, and the
  same atomic switch of `current`

#### Scenario: An unverified staging directory is not published
- **WHEN** the staging input fails the host's verification against the requested SHA
- **THEN** no version is published and `current` keeps pointing at the previously served
  version
