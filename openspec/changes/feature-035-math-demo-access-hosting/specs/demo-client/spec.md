# Spec Delta

## ADDED Requirements

### Requirement: Tester sign-in on the demo page
The demo client SHALL offer a tester sign-in form that posts only the tester's own username and secret to the same-origin demo session route, SHALL reflect the signed-in and signed-out states in the page, and SHALL NOT read, store, or send the session cookie's contents or any upstream API key.

#### Scenario: Sign-in through the page
- **WHEN** a tester submits valid credentials on the page
- **THEN** the client posts to the relative demo session route on its own origin, the page shows the signed-in state, and the session cookie is left to the browser's HttpOnly handling

#### Scenario: Sign-in failure on the page
- **WHEN** the session route refuses the submitted credentials
- **THEN** the page shows a safe failure message without a signed-in state

#### Scenario: Sign-out through the page
- **WHEN** a signed-in tester signs out from the page
- **THEN** the client clears the session server-side and the page returns to the signed-out state
