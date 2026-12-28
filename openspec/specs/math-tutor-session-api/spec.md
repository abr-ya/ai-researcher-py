# math-tutor-session-api Specification

## Purpose

Defines a bounded, authorized Math Tutor exercise session that external API clients can create, read, and advance without a model or browser-specific gateway.

## Requirements

### Requirement: Math Tutor API is feature gated
The service SHALL expose Math Tutor session operations only when `MATH_TUTOR_ENABLED` is true; the default is false.

#### Scenario: Disabled product
- **WHEN** an authorized caller requests a Math Tutor session operation while the feature is disabled
- **THEN** the service answers the fixed 404 error envelope without creating or changing a session

#### Scenario: Existing APIs stay available
- **WHEN** the feature is disabled or enabled
- **THEN** Research, Movie, health, and existing demo operations retain their published behavior

### Requirement: Authorized clients create server-owned exercises
`POST /api/v1/math-tutor/sessions` SHALL require the existing API key and a strict body with an optional level of `basic`, `standard`, or `challenge`, defaulting to `standard`. It SHALL answer 201 with a safe session snapshot and an independent `session_token` returned only at creation. Clients SHALL NOT choose the starting equation, root, or seed.

#### Scenario: Create an exercise
- **WHEN** an authorized client posts `{"level":"basic"}`
- **THEN** the service returns a generated basic exercise, active session revision 0, and a one-time session token

#### Scenario: Reject caller-selected mathematics
- **WHEN** a create request contains an equation, root, seed, or unknown field
- **THEN** the service answers 422 and creates no session

### Requirement: Sessions require an independent private token
The session token SHALL have at least 128 bits of cryptographic entropy, be stored only as a hash, and be checked in constant time. `GET` and message requests SHALL require `X-Math-Session-Token` in addition to the API key. Unknown IDs, missing or wrong tokens, and wrong audiences SHALL receive the same 404 response.

#### Scenario: Read with the right token
- **WHEN** an authorized direct-API client reads its active session with the correct token
- **THEN** the service returns only that session's safe snapshot without returning the token again

#### Scenario: Missing or wrong token
- **WHEN** a caller reads or mutates a session without the correct token
- **THEN** the service answers 404 without disclosing whether the session ID exists

### Requirement: Session state is bounded and recoverable
A session SHALL contain a UUID, direct or demo audience, initial/current safe equation, active/solved status, revision, hint level, remaining messages, idle and absolute expiry, and latest safe feedback. The service SHALL cap retained sessions at 100 per process, messages at 40 per session, idle life at 60 minutes, and absolute life at two hours. An expired or evicted session SHALL answer 404; a process restart may lose sessions.

#### Scenario: Read a current snapshot
- **WHEN** an authorized client reads an active session
- **THEN** the snapshot contains level, equations, status, revision, hint level, remaining messages, expiry, and latest feedback but no root or private token

#### Scenario: Capacity or lifetime ends
- **WHEN** the active-session capacity is reached, or a requested session has expired
- **THEN** creation answers fixed 503 for capacity, while the expired session answers 404 and cannot be mutated

### Requirement: Messages use one strict revisioned operation
`POST /api/v1/math-tutor/sessions/{id}/messages` SHALL accept exactly one `step`, `hint`, or `question` with nonnegative `expected_revision`. A step has one bounded equality, a question has nonempty text of at most 512 characters, and a hint has no text. Every processed message SHALL consume one of 40 turns and increment revision once; stale revisions and solved-session mutations SHALL answer 409 without consuming a turn.

#### Scenario: Stale or terminal mutation
- **WHEN** a message has an old revision or addresses a solved session
- **THEN** the service answers 409 with the existing `http_error` code and preserves session state

#### Scenario: Message budget exhausted
- **WHEN** an active session has no turns remaining
- **THEN** a new message answers 429 with the existing `http_error` code without changing the session

#### Scenario: Invalid message schema
- **WHEN** a message is oversized, missing required data, or carries unknown fields
- **THEN** the service answers 422 without consuming a turn

### Requirement: Step results follow the exact engine
The service SHALL submit learner equalities to the Math Tutor engine. Only `accepted` or `solved` SHALL replace the current equation; `incorrect`, `unsupported`, and `no_progress` SHALL preserve it. A correct isolated integer equality SHALL set status to `solved`; an accepted step SHALL reset the hint level.

#### Scenario: Wrong then equivalent step
- **GIVEN** an exercise equivalent to `2x + 4 = 16`
- **WHEN** the learner submits `2x = 20` and then `4x = 24` using current revisions
- **THEN** the first feedback is `incorrect` without changing the equation and the second is `accepted` with the submitted equation as current

#### Scenario: Completion
- **WHEN** the learner submits a verified isolated integer result
- **THEN** the session becomes `solved`, remains readable until expiry, and accepts no further messages

### Requirement: Hints are deterministic and limited
A hint SHALL return one reviewed Russian principle or operation suggestion based on the current accepted equality, without the root, an evaluated next equality, or model output. Hint level SHALL rise to at most two, stay there on further hints, and reset after an accepted step.

#### Scenario: First and second hint
- **WHEN** a learner asks twice for hints on the same current equation
- **THEN** the service returns two ordered, safe hints with levels one and two

#### Scenario: Repeated hint cap
- **WHEN** a learner asks again at hint level two
- **THEN** the service returns a bounded reminder and keeps hint level two

### Requirement: Free questions return bounded model-assisted intents

A valid `question` SHALL return reviewed `explanation`, `refuse_answer` or `off_topic` feedback (`degraded=false`), deterministic `hint` feedback (`degraded=false`) for a validated `ask_hint` intent within its cap, or the safe degraded `fallback` (`degraded=true`) when the model path is disabled, unavailable, over its provider-path budget or unusable. The question SHALL NOT be echoed or stored; turn, revision, privacy and non-cacheability rules SHALL hold.

#### Scenario: The question rate limit is exceeded

- **WHEN** a tester or direct-API session exceeds the service's own per-minute question-rate limit
- **THEN** the question answers 429 with the existing `http_error` code and a question-rate message without consuming a turn, changing the revision, making a provider call, or leaving the session reserved

#### Scenario: A concept question with a working provider

- **WHEN** a learner asks a concept question in an active session with the model enabled
- **THEN** the response carries a reviewed `explanation` with `degraded=false`, consumes one turn, increments the revision once, and echoes no question text

#### Scenario: An ask_hint intent follows the deterministic hint cap

- **WHEN** the validated model intent is `ask_hint` for an active session
- **THEN** the feedback is the existing deterministic `hint` with `degraded=false`, the hint level rises up to its cap of two, one turn is consumed, the revision increments once, and no model-generated text appears

#### Scenario: A safe refusal

- **WHEN** a learner asks for the answer, or the provider path validates a `refuse_answer` or `off_topic` intent
- **THEN** the feedback is the reviewed refusal or redirection with `degraded=false` and no root, evaluated next equality or raw model text appears

#### Scenario: The model path is unavailable

- **WHEN** a question is asked while the model is disabled, the provider fails or rate-limits, the path exceeds its deadline, or output is unusable
- **THEN** the response is the safe degraded `fallback` with `degraded=true`, deterministic steps and hints remain usable, and the turn and revision accounting still holds

### Requirement: Product responses are private and non-cacheable
All Math Tutor session responses, including errors, SHALL carry `Cache-Control: no-store`. They SHALL never expose a private root, computed next equality, token hash, raw question, secret, or internal exception detail; reviewed feedback SHALL be short Russian text.

#### Scenario: Create, read, feedback and error are inspected
- **WHEN** a client inspects successful and failed Math Tutor responses
- **THEN** each is non-cacheable and contains only the documented safe fields
