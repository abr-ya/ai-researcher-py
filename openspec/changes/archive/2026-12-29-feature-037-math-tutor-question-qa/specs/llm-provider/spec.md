## ADDED Requirements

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
