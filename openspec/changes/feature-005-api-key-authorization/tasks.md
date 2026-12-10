# Tasks

## 1. Authorization dependency

- [ ] 1.1 Add `app/core/security.py` with `require_api_key`, which reads the `X-API-Key` header
      through `APIKeyHeader(auto_error=False)` and the expected key through `Depends(get_settings)`,
      and verify with `uv run python -c "from app.core.security import require_api_key; print('ok')"`
      that the module imports
- [ ] 1.2 Reject a missing header, a value that differs from the configured key and an empty
      configured key with `401`, comparing with `secrets.compare_digest` over UTF-8 bytes, and
      verify with a short `uv run python -c` snippet that a wrong key, a missing key and an
      empty configuration all end in `401` while the correct key passes
- [ ] 1.3 Make the answer carry no fragment of either value: verify that the `detail` of the
      rejection is a fixed sentence and that no part of the header or of the configured key
      appears in it

## 2. Wiring

- [ ] 2.1 Mount the versioned router in `app/main.py` with the dependency, and verify that
      adding it there protects every `/api/v1` route without touching the research endpoints
- [ ] 2.2 Verify that the health router is still mounted separately and answers without a key,
      and that the readiness endpoint answers `503` rather than `401` when the database is
      unreachable
- [ ] 2.3 Verify against the running service that `GET /api/v1/research` answers `401` without
      the header, `401` with a wrong key and `200` with the configured key, and that
      `GET /api/v1/research/{id}` and `DELETE` behave the same way

## 3. Tests

- [ ] 3.1 Add `tests/test_security.py` covering the correct key, the missing key, the wrong
      key, the empty configured key and the empty header sent to an unconfigured service,
      overriding the settings dependency rather than the environment, and verify that
      `uv run pytest tests/test_security.py` passes
- [ ] 3.2 Cover the health endpoints without a key and the readiness answer of `503` with an
      unreachable database, and verify that neither answers `401`
- [ ] 3.3 Verify that no rejection leaks a value: the answered body of every `401` holds none of
      the received value and none of the configured key
- [ ] 3.4 Verify that the existing research tests still pass with the key enabled in their
      application, and that `uv run pytest` stays green

## 4. Documentation

- [ ] 4.1 Document the `X-API-Key` header and the `401` answer in `README.md`, including the
      note that a machine without a configured key cannot call the versioned API, and verify
      that every command in the section runs as written
- [ ] 4.2 Correct `AGENTS.md` §8 to state that the key check is in place, and verify that its
      commands match `README.md`

## 5. Final checks

- [ ] 5.1 Run `uv run ruff check .` and `uv run pytest` over the whole suite and verify that
      both are clean
- [ ] 5.2 Run `openspec validate feature-005-api-key-authorization --strict` and
      `openspec validate --specs --strict`, and verify that both report no problem
- [ ] 5.3 Record the result of every check above in this file, together with the checks that
      were deferred to the manual testing backlog, and verify that no deferred check is
      missing from `docs/manual-testing-backlog.md`

## Workflow follow-up

- Archive the change after the review requirements of `docs/openspec-workflow.md` are
  satisfied.
- Verify the archived result and set the backlog row to `Done`.
