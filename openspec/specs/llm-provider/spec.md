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

### Requirement: A configured real provider implements generation

The system SHALL provide a synchronous real LLM adapter that accepts the existing
provider-neutral generation request and returns the existing provider-neutral result.

#### Scenario: A text completion succeeds

- **WHEN** a caller supplies a valid request and the configured provider returns one text
  completion
- **THEN** the adapter returns that text, provider identity, measured duration, and the
  actual model, finish reason, and token counts when reported

#### Scenario: Optional metadata is absent

- **WHEN** the provider returns usable text but omits actual model, finish reason, or token
  counts
- **THEN** the adapter represents each absent value as unknown and does not invent a
  model identifier or zero usage

#### Scenario: The provider returns unusable content

- **WHEN** the provider returns no usable text completion or malformed required fields
- **THEN** the adapter raises a safe invalid-response provider failure

### Requirement: Real provider failures are bounded and safe

The adapter SHALL enforce a finite call deadline, SHALL not automatically repeat a
potentially billable generation request, and SHALL translate upstream failures into the
existing safe provider error categories without exposing upstream details.

#### Scenario: Credentials are rejected

- **WHEN** the provider rejects the configured credential
- **THEN** the adapter raises an authentication failure without revealing the key or
  upstream body

#### Scenario: Rate limiting or invalid input is reported

- **WHEN** the provider reports rate limiting or an invalid request
- **THEN** the adapter raises the corresponding rate-limited or invalid-request failure
  without exposing the upstream body

#### Scenario: The provider times out or is unavailable

- **WHEN** the provider call reaches its deadline or the provider cannot be reached
- **THEN** the adapter raises a timeout or unavailable failure, respectively, and does
  not start another generation attempt automatically

#### Scenario: An unexpected SDK or response failure occurs

- **WHEN** the provider call fails in an unrecognized way
- **THEN** the adapter raises a safe unavailable or invalid-response failure and does not
  include the raw exception text

### Requirement: Provider access respects the disabled state

The system SHALL prevent a real LLM call when LLM use is disabled, without affecting
existing non-LLM application behavior.

#### Scenario: A caller requests a provider while LLM is disabled

- **WHEN** a caller tries to obtain the real provider while LLM use is disabled
- **THEN** the system rejects the request before constructing a network client or making
  a provider call

#### Scenario: A real provider is closed

- **WHEN** a configured real provider is no longer needed
- **THEN** its network client is closed without requiring a generation call
