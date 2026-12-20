# llm-provider Specification

## Purpose
Defines the provider-neutral generation boundary used by later Research services and LLM adapters, including typed results, safe failures, and deterministic offline substitution.

## Requirements

### Requirement: Generation accepts a provider-neutral request

The system SHALL expose a synchronous generation operation that accepts system and user content, a requested model, a positive maximum output-token count, and an optional temperature without requiring a provider SDK type.

#### Scenario: A valid request is passed to a provider

- **WHEN** a caller supplies system and user content, a model identifier, a positive output limit, and an optional temperature
- **THEN** the provider receives those typed values through the generation contract

#### Scenario: The output limit is invalid

- **WHEN** a caller constructs a generation request with a non-positive maximum output-token count
- **THEN** the contract rejects it before any provider call

### Requirement: Generation returns a typed result

The system SHALL return generated text, provider identity, actual model when known, duration, finish reason when known, and optional token usage in a provider-neutral result.

#### Scenario: A provider reports usage

- **WHEN** a generation finishes and the provider supplies input and output token counts
- **THEN** the result exposes those counts along with the generated content and provider identity

#### Scenario: A provider omits metadata

- **WHEN** a generation finishes without actual-model, finish-reason, or usage metadata
- **THEN** each unavailable field is represented as unknown, not as an invented value or zero

### Requirement: Provider failures have safe stable categories

The system SHALL expose typed failures that let callers distinguish authentication, rate limiting, timeout, invalid request, invalid response, and provider unavailability without exposing credentials or raw provider payloads.

#### Scenario: A provider call times out

- **WHEN** a provider reports a timeout
- **THEN** the generation operation raises a safe failure categorized as timeout

#### Scenario: A provider rejects credentials

- **WHEN** a provider reports an authentication failure
- **THEN** the generation operation raises a safe authentication failure without revealing the credential or raw upstream response

#### Scenario: An unexpected provider failure occurs

- **WHEN** a provider failure does not match a more specific category
- **THEN** the generation operation raises a safe provider-unavailable failure

### Requirement: Offline fake conforms to the generation contract

The system SHALL provide a deterministic fake provider that implements the same generation operation and can return a configured result or safe failure without network access.

#### Scenario: The fake is configured with a result

- **WHEN** a caller invokes the fake with a valid request and a configured result
- **THEN** it returns that result and records the received request without network access

#### Scenario: The fake is configured with a failure

- **WHEN** a caller invokes the fake with a valid request and a configured failure
- **THEN** it raises that failure and records the received request without network access
