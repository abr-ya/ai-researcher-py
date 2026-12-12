# Design

## Context

See `proposal.md` — Why. The application is a plain FastAPI app: every intentional failure
raises `HTTPException` (`401` in `require_api_key`, `404` in the research routes), validation
runs through Pydantic, and anything else reaches Starlette's default `500`. There is no
middleware and no error module yet, and `AGENTS.md` §3 puts the exception handlers in
`app/main.py`.

## Goals / Non-Goals

**Goals**

- One envelope for every failure, built in one place.
- A mapping that a client can rely on without reading the implementation.
- No field of a Pydantic error dict is forwarded verbatim.

**Non-Goals**

- Request ids, localization, RFC 7807, per-field codes.
- Changing a success body or a status code that a published spec fixes.
- Restating the readiness body.

## Decisions

**Global exception handlers on the application, not per-route code.**

`create_app` registers handlers for `HTTPException`, `RequestValidationError`,
`SQLAlchemyError` (specifically `OperationalError`) and `Exception`. A route keeps raising
`HTTPException` with a human sentence and its status; the handler derives `code` from the
status and puts the sentence into `message`. *Alternative:* shaping every response in the
route. Rejected — the `401` comes from a dependency and the `404` of an unknown route from the
router, neither of which a route can shape.

**The validation handler builds details from `loc` and `msg`, never from the raw error dict.**

Pydantic's `errors()` entries carry `input`, `url` and sometimes `ctx` with exception objects:
forwarding them would echo received values and can even break JSON encoding. The handler keeps
only the field path (dropping the leading `body` segment) and the message, and strips
Pydantic's `"Value error, "` prefix. Errors whose type is `json_invalid` mean the body was not
JSON at all, so they answer `400`; every other validation error answers `422`. *Alternative:*
forward the list as-is under `details`. Rejected — it exposes the request and is not stable.

**`OperationalError` answers `503`, every other unhandled exception answers `500`.**

A database that refuses or drops the connection is a temporarily unavailable dependency, which
is what `503` means; a bug is `500`. Both bodies are fixed sentences, and the exception is
logged with its traceback on the server only. *Alternative:* map every `SQLAlchemyError` to
`503`. Rejected — an integrity error is a bug or a bad request, not an outage.

**The readiness answer is excluded on purpose.**

`/health/ready` answers a status body that load balancers and orchestrators parse; replacing
its `503` with an envelope would break them and contradict `service-health` for no gain. It
remains the one documented non-envelope answer.

**`http_error` is the fallback code.**

A status without a dedicated code (`405`, `409`, …) still gets the envelope, with `http_error`
and Starlette's phrase. This keeps the shape universal without pretending the MVP publishes a
code for it. *Alternative:* invent a code per status. Rejected — those statuses are not part of
the MVP contract and would be guesses.

## Risks / Trade-offs

- [Clients of the pre-release service read `detail`] → the contract is marked **BREAKING** and
  documented in `README.md`; no client outside the repository exists yet.
- [A handler that serialises an exception can leak it] → handlers never read the exception
  text into the body; tests assert the absence of the traceback, the exception message, the
  database host and the configured key.
- [The new page becomes a second source of truth that drifts from OpenSpec] → the page links to
  the normative specs and its examples are checked against the running service; a behavior
  change updates the spec first, then the page.
- [An unexpected error inside a handler answers Starlette's default] → handlers only build
  plain dicts and strings; no database or settings call happens there.
- [Tests with `TestClient` re-raise instead of reading the `500` answer] → the `500` test
  builds its client with `raise_server_exceptions=False`.
- [Exception handler registration order differs between FastAPI and Starlette] → the handlers
  are registered through `add_exception_handler` in `create_app`, and the tests exercise each
  path through a real request, not by calling the handler.

## Migration Plan

No data or configuration migration. Rollback is a revert of the commit; clients that read
`detail` would have to be rolled back with it, which the breaking-change note covers.

## Open Questions

None.
