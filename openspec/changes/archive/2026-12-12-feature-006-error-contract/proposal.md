# Proposal

## Why

Every failed request now answers a different shape: an intended `401`/`404` answers
FastAPI's `{"detail": "..."}`, a validation failure answers a Pydantic payload that also
carries the received input, an unknown route answers Starlette's default, and an unhandled
exception answers plain text. A client cannot write one error parser, and several of those
shapes expose internals. `AGENTS.md` §9 keeps the error body as an open question that must be
published as a spec before it is implemented; this change is that spec.

## What Changes

- **BREAKING**: every failed answer of the versioned API becomes one JSON envelope
  `{"error": {"code", "message", "details"?}}` instead of `{"detail": ...}`, plain text or a
  validation list.
- The status code chooses a stable machine-readable `code`: `400` `bad_request`, `401`
  `unauthorized`, `404` `not_found`, `422` `validation_error`, `500` `internal_error`, `503`
  `service_unavailable`.
- A `422` carries one `details` entry per violation with the field path and a message, and
  never the received value.
- A malformed request body answers `400` rather than FastAPI's default `422`.
- A database that cannot be reached answers `503` instead of a leaked `500`; every unhandled
  exception answers a fixed `500` body and is logged only on the server.
- The readiness endpoint keeps its status body (`status` / `database`) and does not adopt the
  envelope.

**Out of scope**: request ids and correlation ids, localized messages, RFC 7807
`application/problem+json`, per-field error codes, retries, and the database timeouts of
`debt-001-bounded-database-calls`.

**Affected layers**: `api`.

## Capabilities

### New Capabilities

- `error-contract`: the error envelope, the status-to-code mapping, the validation details
  and the rule that no internal detail or secret reaches a client.

### Modified Capabilities

None. `research-api`, `api-key-authorization` and `service-health` publish status codes and
behavior, not body shapes; the readiness body stays as `service-health` describes it.

## Impact

- `app/schemas/error.py` and `app/api/errors.py` (new): the wire models and the exception
  handlers.
- `app/main.py`: handlers registered on the application.
- `app/core/security.py`: the `401` keeps its fixed sentence, now wrapped in the envelope.
- `app/api/v1/research.py` and `app/api/v1/health.py`: unchanged status codes; the readiness
  schema comment stops calling its body provisional.
- `docs/api-contract.md` (new): the one published description of the answers — common rules,
  the success bodies (research record, page, `204`, health) and the error envelope with its
  code table, examples and no-internals rule. `README.md` and `AGENTS.md` link to it instead of
  restating it; the OpenSpec specs stay normative.
- `tests/`: the two `{"detail": ...}` assertions move to the envelope, and a new
  `tests/test_errors.py` covers every mapping and the absence of leaks.
- `README.md` and `AGENTS.md`: the error body is documented by reference and the open question
  is closed.
