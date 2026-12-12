# Tasks

## 1. Envelope and handlers

- [x] 1.1 Add `app/schemas/error.py` with the envelope models (code, message, optional
      details), and verify that the module imports
- [x] 1.2 Add `app/api/errors.py` with the handlers: `HTTPException` mapped by status,
      `RequestValidationError` split into `400` for `json_invalid` and `422` with
      `field` / `message` details for everything else, `OperationalError` as `503`, and any
      other exception as a fixed `500`; verify that a blank title, a malformed body, a missing
      key and a missing route answer the planned bodies
- [x] 1.3 Register the handlers in `create_app` and verify that the health router and the
      versioned router keep their mounts and that the readiness `503` body is unchanged

## 2. Tests

- [x] 2.1 Add `tests/test_errors.py` covering `401`, `404` for a missing record and for an
      unknown route, `422` with one detail per field, `400` for a body that is not JSON, `500`
      for an unexpected exception with `raise_server_exceptions=False`, and `503` for a
      database error, and verify that every body has the envelope and no `input` value,
      traceback, exception message, host or key
- [x] 2.2 Update the two `{"detail": ...}` assertions of `tests/test_security.py` to the
      envelope, and verify that the whole suite is green
- [x] 2.3 Verify that a successful `201`, `200`, `204` answer carries no envelope and that
      `204` stays bodyless

## 3. Documentation

- [x] 3.1 Add `docs/api-contract.md` as the one published description of the responses: common
      rules (JSON, UUID, UTC ISO-8601, `X-API-Key`, `/api/v1`, health outside the prefix), the
      success bodies (research record, list page, `201`/`200`/`204`, health), the error
      envelope, the status-to-code table with a body example for `400`, `401`, `404`, `422`,
      `500` and `503`, the `details` shape, the no-internals rule and the readiness exception,
      plus links to the normative OpenSpec specs, and verify that every example matches a real
      answer of the service
- [x] 3.2 Point `README.md` at `docs/api-contract.md` for the full contract instead of
      restating it, and verify that the documented `curl` examples produce the documented
      bodies
- [x] 3.3 Close open question 1 in `AGENTS.md` §9, state the contract in §5 as a reference to
      `docs/api-contract.md`, and verify that no other document still calls the error shape
      open

## 4. Live checks

- [x] 4.1 Against the running service, verify `401`, `404`, `422`, `400`, the readiness `503`
      and the absence of the key and of a traceback in every body
- [x] 4.2 Verify that the server log holds the traceback of a forced failure while the client
      answer holds only the fixed sentence

## 5. Final checks

- [x] 5.1 Run `uv run ruff check .`, `uv run pytest`,
      `openspec validate feature-006-error-contract --strict` and
      `openspec validate --specs --strict`, and verify that all four are clean
- [x] 5.2 Record every result in this file and verify that no check was deferred to
      `docs/manual-testing-backlog.md`

## Verification

Run on 2026-12-12 on Linux 6.8.0 with uv 0.13.13 and CPython 3.13.18. The live checks ran
against the development server on `http://127.0.0.1:8000` and the Neon database named by the
local `.env`; the `503` and `500` checks ran against throwaway servers on ports `8011` and
`8012` with an unreachable database and a route that raises. Nothing was created or deleted in
the database.

| Command | Result |
|---|---|
| `uv run ruff check .` | `All checks passed!` |
| `uv run pytest` | `122 passed, 1 warning` — the warning is the Starlette `httpx2` deprecation, not a failure |
| `openspec validate feature-006-error-contract --strict` | `Change 'feature-006-error-contract' is valid` |
| `openspec validate --specs --strict` | `7 passed, 0 failed` |
| `GET /api/v1/research` without the key | `401` `{"error":{"code":"unauthorized","message":"Invalid or missing API key"}}` |
| `GET /api/v1/research/{unknown}` with the key | `404` `{"error":{"code":"not_found","message":"Research not found"}}` |
| `POST` a blank title | `422` with `details: [{"field": "title", "message": "title must not be blank"}]` |
| `GET /api/v1/research/not-a-uuid` | `422` naming `research_id`, with the fixed UUID message and no fragment of the value |
| `POST` a body that is not JSON | `400` `{"error":{"code":"bad_request","message":"Malformed request body"}}` |
| `GET /api/v1/research?limit=1` with the key | `200` `{"items":[],"total":0,"limit":1,"offset":0}`, no envelope |
| `GET /api/v1/research` against an unreachable database | `503` `{"error":{"code":"service_unavailable","message":"Service temporarily unavailable"}}` |
| `GET /health/ready` against an unreachable database | `503` `{"status":"not_ready","database":"unavailable"}`, not the envelope |
| `GET /boom` of a throwaway app that raises | `500` `{"error":{"code":"internal_error","message":"Internal server error"}}`; the log holds the traceback and the exception text |
| `grep` of every answered body for the key, the database host, a SQL fragment and `Traceback` | not found |

No check of this change was deferred: everything above ran against a real server, so
`docs/manual-testing-backlog.md` gains no row.

## Workflow follow-up

- Archive the change after the review requirements of `docs/openspec-workflow.md` are
  satisfied; the archive creates `openspec/specs/error-contract/spec.md`.
- Verify the archived result and set the backlog row to `Done`.
