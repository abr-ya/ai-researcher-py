# Spec Delta

## ADDED Requirements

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
