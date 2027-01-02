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
The demo client SHALL keep the fixed-question technical model smoke in a clearly labeled secondary technical view inside the protected page and SHALL keep developer-only fixtures labeled as samples. The learner-facing Math Tutor journey SHALL NOT show technical-sprint labels, token counts, cost or raw JSON. The technical view SHALL label an answer as real only after a successful authenticated fixed-question call and SHALL NOT claim a real tutoring response when unavailable.

#### Scenario: Offline response preview
- **WHEN** the developer selects the local fixture preview in the development build
- **THEN** the technical view shows the fixed-question example, a clearly labeled sample response, and available or unknown sample usage without contacting a model

#### Scenario: Offline failure preview
- **WHEN** the developer selects the local failure fixture
- **THEN** the technical view shows a safe failure state and offers a way back to idle

#### Scenario: Active tester starts a real action
- **WHEN** a signed-in active tester starts the fixed model smoke from the secondary technical view
- **THEN** the view shows a pending state, sends no prompt or upstream key from the browser, and prevents duplicate submission while the request is in flight

#### Scenario: Real answer and usage are shown
- **WHEN** the authenticated technical action returns a successful interaction
- **THEN** the technical view shows the returned bounded answer as a real technical smoke result, shows reported token counts or unknown usage, and refreshes that tester's recent history and total

#### Scenario: Real action fails
- **WHEN** the technical action is disabled, rate limited, unavailable or fails safely
- **THEN** the technical view shows a safe failure or unavailable state without inventing an answer or usage value, and the tester can inspect the refreshed history

#### Scenario: Access changes during use
- **WHEN** the session becomes suspended, revoked or expired before a technical action or history request
- **THEN** the view follows the existing suspended or signed-out flow and shows no other tester's records

#### Scenario: Learner view stays free of technical details
- **WHEN** an active tester is on the learner home, workspace, help or completion view
- **THEN** no technical-sprint label, token count, cost or raw JSON is shown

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
The demo client SHALL show a learner home inside the protected `/demo/` flow where an active tester chooses one supported level and starts an exercise. The workspace SHALL show the original and current equation, one step input, remaining turns and an in-memory newest-first chat dialogue pairing each learner request with the tutor response; correctness is not calculated in the browser.

#### Scenario: Tester starts an exercise
- **WHEN** an active tester chooses one supported level on the learner home and starts an exercise
- **THEN** the page creates the session through the same-origin demo API, shows the server-issued initial and current equation, level, active state and remaining turns with an empty timeline, and prevents duplicate creation

#### Scenario: Tester advances an exercise
- **WHEN** the tester submits a step with the current revision
- **THEN** the workspace shows the returned equation, safe feedback and remaining turns, keeps the last accepted equation on rejection, and adds a distinct chat exchange with the learner step and tutor response for the accepted, rejected, unsupported or no-progress attempt while preventing duplicate submission

#### Scenario: Question receives the temporary fallback
- **WHEN** the tester submits a free question and the server returns the safe fallback
- **THEN** the workspace labels the returned fixed fallback as degraded/temporary and does not present it as a raw model answer or reveal an answer

#### Scenario: Tester requests a hint
- **WHEN** the tester activates the dedicated Hint action
- **THEN** the workspace sends a hint request with the current revision, shows a pending state, and adds a chat exchange showing that a hint was requested together with the returned server-controlled hint

#### Scenario: Tester asks a question
- **WHEN** the tester submits a question through the dedicated Ask Tutor action
- **THEN** the workspace shows the learner's question text with the reviewed explanation, refusal, off-topic response or safe fallback returned by the server, labels degraded feedback as such, and does not expose raw model output or an answer

#### Scenario: Exercise is solved
- **WHEN** the server returns a solved session
- **THEN** the completion view shows success and the solved equation, stops offering message actions, and offers a next-exercise action without allowing further mutation of the solved session

### Requirement: Math Tutor browser recovery
The demo client SHALL reconcile a revision conflict or ambiguous mutation result by reading the current session before offering a deliberate retry. It SHALL present clear recovery states for expiry, stale revision, network or service failure, disabled Math Tutor, auth loss and restart with confirmation when discarding active work, and SHALL distinguish unavailable or disabled Math Tutor from learner feedback.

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

#### Scenario: Limit refusal identifies the limit
- **WHEN** creation or a message returns 429
- **THEN** the page reads the fixed server reason and shows a distinct safe message for the three-session demo limit, the exhausted session message limit, or the question rate limit without inventing an exercise or consuming a local turn

#### Scenario: Client failure explains the next step
- **WHEN** the network request fails, the server returns an unexpected 4xx/5xx, or the response body is malformed
- **THEN** the page shows a distinct safe Russian message for a connection problem, a temporary trainer failure or an unexpected response instead of one generic phrase, without inventing state

#### Scenario: Restart discards active work
- **WHEN** the tester starts a new exercise or restarts while an active session has progress
- **THEN** the page asks for confirmation before discarding the active work and clears the previous timeline only after confirmation

#### Scenario: Tester access changes during recovery
- **WHEN** a recovery request reports suspension or lost authorization
- **THEN** the page clears the private exercise state and follows the existing suspended or signed-out flow

### Requirement: Math Tutor browser state stays private
The demo client SHALL keep the Math session token, display-only conversation and timeline in memory, use the token only in the documented header on same-origin session requests, and clear private exercise and timeline state when tester access ends, changes or a new exercise starts. It SHALL render equations and feedback as text and SHALL NOT expose the API key or private root.

#### Scenario: Protected session requests
- **WHEN** the tester reads or advances an exercise
- **THEN** the browser sends `X-Math-Session-Token` to the relative demo route without sending `X-API-Key` or placing the token in a URL

#### Scenario: Tester access changes
- **WHEN** the tester signs out, becomes suspended, or loses authorization during an exercise request
- **THEN** the page clears the Math token, timeline and private exercise view and follows the existing access state

#### Scenario: New exercise clears old state
- **WHEN** the tester confirms a next exercise or restart
- **THEN** the previous session token and timeline are cleared and no old equation or feedback remains visible

#### Scenario: Late response from prior session
- **WHEN** a previous session's create or message response arrives after a restart, new exercise or sign-out
- **THEN** the late response is ignored and does not alter the visible learner state

#### Scenario: Reload and text rendering
- **WHEN** the page reloads or receives markup-like equation or feedback text
- **THEN** no Math token, timeline or conversation is restored from browser persistence, and received text is rendered without executing markup

### Requirement: Math Tutor responsive and accessible learner layout
The demo client SHALL present the learner home, workspace, help and completion views with a responsive and accessible layout using semantic controls, visible labels, keyboard focus, live status announcements and readable escaped equations, with a bounded chat dialogue and inputs/help reachable on phones. In an active exercise, the step form and help controls SHALL appear immediately after the remaining-message and hint counts and before the dialogue in reading order.

#### Scenario: Phone layout
- **WHEN** the learner views the Math Tutor flow at 320 px or 390 px width
- **THEN** the primary start action remains reachable, the step form and help controls appear between the remaining counts and bounded dialogue, the newest chat exchange remains readable, and equations and controls do not require horizontal scrolling

#### Scenario: Tablet and desktop layout
- **WHEN** the learner views the workspace at 768 px or desktop width
- **THEN** the equation, feedback, controls and timeline use the available width with readable typography and visible hierarchy

#### Scenario: Keyboard navigation
- **WHEN** the learner navigates with Tab, Enter and Space
- **THEN** every action is reachable and operable, focus is visible, and the active control is identifiable without color alone

#### Scenario: Status and errors are announced
- **WHEN** loading, pending, feedback, recovery or error state changes
- **THEN** the interface exposes a readable status or alert region and does not rely on color alone to communicate the state
