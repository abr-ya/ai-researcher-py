# Spec Delta

## REMOVED Requirements

### Requirement: Free questions have an honest temporary fallback

**Reason**: The temporary fixed fallback was the `feature-029` placeholder before model integration; `feature-030` replaces it with bounded model-assisted intents (MATH-006–007 in the Math Tutor product backlog).
**Migration**: A valid `question` now returns the bounded model-assisted feedback defined by the new requirement "Free questions return bounded model-assisted intents" and the `math-tutor-tools` capability; provider-side failures keep a safe degraded fallback with the same accounting.

## ADDED Requirements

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
