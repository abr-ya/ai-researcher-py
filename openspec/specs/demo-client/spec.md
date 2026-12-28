# Demo Client Specification

## Purpose

The demo client gives invited users a separate browser interface for product capabilities while keeping the API service independent and server credentials out of browser assets.

## Requirements

### Requirement: Independent demo client build
The demo client SHALL produce a browser artifact independently of the Python API image and SHALL start locally without requiring a live API or provider credential.

#### Scenario: Offline local startup
- **WHEN** a developer installs the locked client dependencies and starts the documented local development command without API credentials
- **THEN** the Math Tutor technical page loads locally with fixture-driven content and no live request is required

#### Scenario: Independent production build
- **WHEN** a developer runs the documented client build command
- **THEN** the build produces static browser assets without rebuilding or modifying the Python API image

### Requirement: Math Tutor technical page states
The demo client SHALL provide a Math Tutor page with a visible technical-sprint label and distinct idle, pending, result, and failure presentations. Offline fixtures SHALL remain clearly labeled as samples. The page SHALL label an answer as real only after a successful authenticated fixed-question call; an unavailable action SHALL NOT claim that a real tutoring response was produced.

#### Scenario: Offline response preview
- **WHEN** the developer selects the local fixture preview
- **THEN** the page shows the fixed-question example, a clearly labeled sample response, and available or unknown sample usage without contacting a model

#### Scenario: Offline failure preview
- **WHEN** the developer selects the local failure fixture
- **THEN** the page shows a safe failure state and offers a way back to idle

#### Scenario: Active tester starts a real action
- **WHEN** a signed-in active tester starts the fixed model smoke
- **THEN** the page shows a pending state, sends no prompt or upstream key from the browser, and prevents duplicate submission while the request is in flight

#### Scenario: Real answer and usage are shown
- **WHEN** the authenticated action returns a successful interaction
- **THEN** the page shows the returned bounded answer as a real technical smoke result, shows reported token counts or unknown usage, and refreshes that tester's recent history and total

#### Scenario: Real action fails
- **WHEN** the action is disabled, rate limited, unavailable or fails safely
- **THEN** the page shows a safe failure or unavailable state without inventing an answer or usage value, and the tester can inspect the refreshed history

#### Scenario: Access changes during use
- **WHEN** the session becomes suspended, revoked or expired before an action or history request
- **THEN** the page follows the existing suspended or signed-out flow and shows no other tester's records

### Requirement: Browser credential boundary
The demo client SHALL use same-origin relative paths for future API calls and SHALL NOT contain an API key, provider credential, or tester credential in its source, built assets, or runtime configuration.

#### Scenario: Built artifact inspection
- **WHEN** the client is built for review
- **THEN** its assets and configuration contain no backend or provider credential and do not require a browser-supplied `X-API-Key`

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

### Requirement: Protected Math Tutor exercise flow
The demo client SHALL let an active signed-in tester create a Math Tutor exercise at a chosen supported level and submit steps, hints, and free questions through the same-origin demo API. It SHALL show the safe session snapshot and latest feedback without calculating correctness in the browser.

#### Scenario: Tester starts an exercise
- **WHEN** an active tester chooses a supported level and starts an exercise
- **THEN** the page shows the server-issued initial and current equation, level, remaining messages, and active state

#### Scenario: Tester advances an exercise
- **WHEN** the tester submits a step or requests a hint with the current revision
- **THEN** the page shows the returned equation, feedback, hint level, revision, and remaining messages, and prevents duplicate submission while the request is pending

#### Scenario: Question receives the temporary fallback
- **WHEN** the tester submits a free question before model tutoring is available
- **THEN** the page labels the returned fixed fallback as a temporary response and does not present it as a model answer

#### Scenario: Exercise is solved
- **WHEN** the server returns a solved session
- **THEN** the page shows completion, stops offering messages for that session, and offers a new exercise

### Requirement: Math Tutor browser recovery
The demo client SHALL reconcile a revision conflict or ambiguous mutation result by reading the current session before offering a deliberate retry. It SHALL offer a new exercise when the session is unavailable and SHALL distinguish unavailable or disabled Math Tutor from learner feedback.

#### Scenario: Revision conflict
- **WHEN** a message returns 409
- **THEN** the client reads the session, shows its current revision and state, and does not automatically resubmit the message

#### Scenario: Ambiguous mutation failure
- **WHEN** a message times out or fails without a trustworthy result
- **THEN** the client attempts a session read and asks the tester to decide whether to retry

#### Scenario: Session expires or is lost
- **WHEN** a session read returns 404 after expiry, eviction, or server restart
- **THEN** the page discards the old session and offers a new exercise

#### Scenario: Product is disabled or capacity is exhausted
- **WHEN** creation returns 404, 429, or 503
- **THEN** the page shows a safe unavailable or limit message without inventing an exercise or consuming a local turn

### Requirement: Math Tutor browser state stays private
The demo client SHALL keep the Math session token and display-only conversation in memory, use the token only in the documented header on same-origin session requests, and clear private exercise state when tester access ends or changes. It SHALL render equations and feedback as text and SHALL NOT expose the API key or private root.

#### Scenario: Protected session requests
- **WHEN** the tester reads or advances an exercise
- **THEN** the browser sends `X-Math-Session-Token` to the relative demo route without sending `X-API-Key` or placing the token in a URL

#### Scenario: Tester access changes
- **WHEN** the tester signs out, becomes suspended, or loses authorization during an exercise request
- **THEN** the page clears the Math token and private exercise view and follows the existing access state

#### Scenario: Reload and text rendering
- **WHEN** the page reloads or receives markup-like equation or feedback text
- **THEN** no Math token or conversation is restored from browser persistence, and received text is rendered without executing markup
