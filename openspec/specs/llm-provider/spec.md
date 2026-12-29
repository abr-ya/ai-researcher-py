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

The system SHALL return generated text when present, model-selected tool calls when present, provider identity, actual model when known, duration, finish reason when known, and optional token usage in a provider-neutral result. A successful result SHALL contain usable text or at least one well-formed tool call.

#### Scenario: A provider reports usage

- **WHEN** a generation finishes and the provider supplies input and output token counts
- **THEN** the result exposes those counts along with the generated content and provider identity

#### Scenario: A provider omits metadata

- **WHEN** a generation finishes without actual-model, finish-reason, or usage metadata
- **THEN** each unavailable field is represented as unknown, not as an invented value or zero

#### Scenario: A tool-only response

- **WHEN** a provider selects one or more valid tool calls and supplies no text
- **THEN** the result contains those calls, represents text as an empty string, and retains reported metadata

#### Scenario: Neither text nor a valid call is present

- **WHEN** a provider returns no usable text and no well-formed tool call
- **THEN** the result is rejected as a safe invalid-response failure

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

### Requirement: Tool-capable requests preserve the text-only call shape

The generation request SHALL optionally carry provider-neutral tool declarations and ordered continuation messages without requiring SDK types. Omitting both SHALL preserve the existing text-only request behavior.

#### Scenario: Text-only generation

- **WHEN** a caller supplies the existing system prompt, user prompt, model, output limit, and optional temperature without tools or continuation
- **THEN** the provider receives the same text-only call shape as before this change

#### Scenario: Tools are declared

- **WHEN** a caller supplies tool names, descriptions, and parameter schemas as plain data
- **THEN** the provider receives those definitions without a provider SDK type entering the caller's contract

#### Scenario: Tool result continues a conversation

- **WHEN** a caller supplies an earlier assistant tool call and a server tool result with the matching call identifier
- **THEN** the provider receives them in order with that identifier preserved and can produce a subsequent answer or tool call

#### Scenario: A continuation has an orphan result

- **WHEN** a caller supplies a tool result without a preceding matching assistant call
- **THEN** the contract rejects the continuation before a provider call

### Requirement: Selected tool calls remain untrusted data

The provider result SHALL expose each selected call's identifier, name, and raw argument string without executing it or treating its arguments as validated input.

#### Scenario: Several calls are selected

- **WHEN** the provider returns multiple well-formed tool calls in one response
- **THEN** the result preserves their order, identifiers, names, and raw argument strings

#### Scenario: Arguments are not valid JSON

- **WHEN** a selected call has a string argument payload that is not valid JSON
- **THEN** the result preserves the raw string for the caller to validate and does not execute the call

#### Scenario: A required call field is malformed

- **WHEN** a selected call lacks a usable identifier, name, or string argument payload
- **THEN** the provider raises a safe invalid-response failure without exposing the raw upstream payload

### Requirement: Real adapter transports tool calls without executing them

The real provider adapter SHALL translate optional tool declarations and continuation messages to the configured provider and translate selected tool calls back into the provider-neutral result, while preserving its existing deadline, retry, and safe-error behavior.

#### Scenario: A tool round trip

- **WHEN** the provider selects a tool and a later request returns a result under the same call identifier
- **THEN** the adapter transports the selected call and correlated result in their original order without invoking a tool itself

#### Scenario: Provider failure during a tool-capable call

- **WHEN** a tool-capable provider call times out or returns an upstream error
- **THEN** the adapter uses the existing safe failure category and does not repeat the billable call automatically

### Requirement: Offline fake can script tool-call rounds

The offline fake SHALL support a deterministic sequence of provider-neutral results or safe failures and record each request without network access, while its existing one-outcome configuration remains valid.

#### Scenario: A scripted tool call and final answer

- **WHEN** the fake is configured with a tool-call result followed by a text result
- **THEN** successive requests return those results in order and both requests are recorded

#### Scenario: The script is exhausted

- **WHEN** the caller makes more requests than the configured outcomes
- **THEN** the fake fails deterministically without making a network request

### Requirement: A caller may request one JSON object

The provider-neutral generation request SHALL optionally specify `response_format="json_object"`. The Polza adapter SHALL send the corresponding JSON-object response format to the provider only when requested. An omitted format SHALL preserve the existing text-only or tool-capable request shape. Requesting the format SHALL NOT replace caller-side validation of the returned content.

#### Scenario: A continuation requests JSON-object format

- **WHEN** a caller sets `response_format="json_object"` on a generation request with a tool continuation
- **THEN** the adapter sends the provider's JSON-object response format on that call and preserves the continuation order and call identifier

#### Scenario: A caller omits the format

- **WHEN** a caller sends a text-only or tool-capable request without `response_format`
- **THEN** the adapter omits the provider response-format field and retains the existing request shape

#### Scenario: An unsupported format is supplied

- **WHEN** a caller supplies a response format other than `json_object` or `None`
- **THEN** the request is rejected before a provider call
