# Spec Delta

## ADDED Requirements

### Requirement: Tester sign-in on the demo page
The demo client SHALL offer a tester sign-in form at `/demo/login/` that posts only the tester's own `username` and `secret` to the same-origin demo session route, SHALL reflect the signed-in, suspended and signed-out states in the page, SHALL restore the state through `GET /api/demo/v1/session` on load, and SHALL NOT read, store, or send the session cookie's contents or any upstream API key.

#### Scenario: Sign-in through the page
- **WHEN** a tester submits valid credentials on the page
- **THEN** the client posts to the relative demo session route on its own origin, the page shows the signed-in state, and the session cookie is left to the browser's HttpOnly handling

#### Scenario: Sign-in failure on the page
- **WHEN** the session route refuses the submitted credentials
- **THEN** the page shows a safe failure message without a signed-in state

#### Scenario: Signed-in state after reload
- **WHEN** the protected page loads with a valid session cookie
- **THEN** the client calls `GET /api/demo/v1/session` and shows the signed-in state without asking for credentials again

#### Scenario: Suspended tester on the page
- **WHEN** the session probe reports the suspended status
- **THEN** the page shows the fixed suspended notice and offers no protected action

#### Scenario: Sign-out through the page
- **WHEN** a signed-in tester signs out from the page
- **THEN** the client clears the session server-side and the page returns to the signed-out state
