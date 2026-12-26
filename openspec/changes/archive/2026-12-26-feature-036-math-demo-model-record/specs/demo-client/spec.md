# Spec Delta

## MODIFIED Requirements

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
