# Spec Delta

## ADDED Requirements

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
