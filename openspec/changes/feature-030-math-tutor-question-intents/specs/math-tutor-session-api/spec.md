# Spec Delta

## REMOVED Requirements

### Requirement: Free questions have an honest temporary fallback

**Reason**: The temporary fixed fallback was the `feature-029` placeholder before model integration; `feature-030` replaces it with bounded model-assisted intents (MATH-006–007 in the Math Tutor product backlog).
**Migration**: A valid `question` now returns the bounded model-assisted feedback defined by the new requirement "Free questions return bounded model-assisted intents" and the `math-tutor-tools` capability; provider-side failures keep a safe degraded fallback with the same accounting.

## ADDED Requirements

### Requirement: Free questions return bounded model-assisted intents

A valid `question` SHALL return one reviewed Russian `explanation`, `refuse_answer` or `off_topic` feedback produced through the bounded model question path, or a safe degraded fallback when that path is disabled, unavailable, over budget or returns unusable output. The question SHALL NOT be echoed or stored, and a processed question SHALL follow the existing turn, revision, privacy and non-cacheability requirements.

#### Scenario: The question rate limit is exceeded

- **WHEN** a tester exceeds the service's own question-rate limit
- **THEN** the question answers 429 with the existing `http_error` code without consuming a turn or making a provider call

#### Scenario: A concept question with a working provider

- **WHEN** a learner asks a concept question in an active session with the model enabled
- **THEN** the response carries a reviewed `explanation`, consumes one turn, increments the revision once, and echoes no question text

#### Scenario: A safe refusal

- **WHEN** a learner asks for the answer, or the provider path validates a `refuse_answer` or `off_topic` intent
- **THEN** the feedback is the reviewed refusal or redirection and no root, evaluated next equality or raw model text appears

#### Scenario: The model path is unavailable

- **WHEN** a question is asked while the model is disabled, the provider fails, or the path is over budget
- **THEN** the response is the safe degraded fallback with `degraded=true`, deterministic steps and hints remain usable, and the turn and revision accounting still holds
