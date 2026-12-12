# Tasks

## 1. Envelope and handlers

- [ ] 1.1 Add `app/schemas/error.py` with the envelope models (code, message, optional
      details), and verify that the module imports
- [ ] 1.2 Add `app/api/errors.py` with the handlers: `HTTPException` mapped by status,
      `RequestValidationError` split into `400` for `json_invalid` and `422` with
      `field` / `message` details for everything else, `OperationalError` as `503`, and any
      other exception as a fixed `500`; verify that a blank title, a malformed body, a missing
      key and a missing route answer the planned bodies
- [ ] 1.3 Register the handlers in `create_app` and verify that the health router and the
      versioned router keep their mounts and that the readiness `503` body is unchanged

## 2. Tests

- [ ] 2.1 Add `tests/test_errors.py` covering `401`, `404` for a missing record and for an
      unknown route, `422` with one detail per field, `400` for a body that is not JSON, `500`
      for an unexpected exception with `raise_server_exceptions=False`, and `503` for a
      database error, and verify that every body has the envelope and no `input` value,
      traceback, exception message, host or key
- [ ] 2.2 Update the two `{"detail": ...}` assertions of `tests/test_security.py` to the
      envelope, and verify that the whole suite is green
- [ ] 2.3 Verify that a successful `201`, `200`, `204` answer carries no envelope and that
      `204` stays bodyless

## 3. Documentation

- [ ] 3.1 Add `docs/api-contract.md` as the one published description of the responses: common
      rules (JSON, UUID, UTC ISO-8601, `X-API-Key`, `/api/v1`, health outside the prefix), the
      success bodies (research record, list page, `201`/`200`/`204`, health), the error
      envelope, the status-to-code table with a body example for `400`, `401`, `404`, `422`,
      `500` and `503`, the `details` shape, the no-internals rule and the readiness exception,
      plus links to the normative OpenSpec specs, and verify that every example matches a real
      answer of the service
- [ ] 3.2 Point `README.md` at `docs/api-contract.md` for the full contract instead of
      restating it, and verify that the documented `curl` examples produce the documented
      bodies
- [ ] 3.3 Close open question 1 in `AGENTS.md` §9, state the contract in §5 as a reference to
      `docs/api-contract.md`, and verify that no other document still calls the error shape
      open

## 4. Live checks

- [ ] 4.1 Against the running service, verify `401`, `404`, `422`, `400`, the readiness `503`
      and the absence of the key and of a traceback in every body
- [ ] 4.2 Verify that the server log holds the traceback of a forced failure while the client
      answer holds only the fixed sentence

## 5. Final checks

- [ ] 5.1 Run `uv run ruff check .`, `uv run pytest`,
      `openspec validate feature-006-error-contract --strict` and
      `openspec validate --specs --strict`, and verify that all four are clean
- [ ] 5.2 Record every result in this file and verify that no check was deferred to
      `docs/manual-testing-backlog.md`

## Verification

To be filled after the checks run.
