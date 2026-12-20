# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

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
