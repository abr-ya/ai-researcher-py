# Proposal

## Why

Every endpoint of `/api/v1` answers anyone who can reach the service: a research task can be
created and deleted without any credential. `docs/MVP_0.1.md` §8 fixes a single API key as
the authorization of MVP 0.1, and the API is the product of the stage, so this gap is the one
that makes the service unsafe to expose. The change is also the last one before the error
contract, so it has to reject a request without inventing an error body that `feature-006`
will replace.

## What Changes

- Add `app/core/security.py` — the `require_api_key` dependency: it reads the expected key
  from the settings, compares the header with it in constant time and rejects the request
  with `401` when the header is missing, wrong, or the configured key is empty.
- Wire the dependency once, on the versioned router, so every `/api/v1` endpoint requires the
  key and a new endpoint cannot be added unprotected by accident.
- Leave `/health` and `/health/ready` open, as the published `service-health` spec requires.
- Keep the key out of everything observable: no value in a response, an error message or a
  log line; the header is read and compared, never echoed.
- Add the tests of the change: a correct key, a missing key, a wrong key, an empty configured
  key, the health endpoints without a key, and the absence of the key in the answered body.
- Document the header in `README.md` and correct the note in `AGENTS.md` §8 that says the key
  check has not landed yet.

**Out of scope**: accounts, roles, JWT and any other identity model — MVP 0.1 is a single key
by design; the structured error body (`feature-006`); the isolated test database
(`feature-007`); deployment (`ops-001`). The `401` body stays the FastAPI default and becomes
a published contract only with `feature-006`.

**Affected layers**: `auth`, `api`, `docs`.

## Capabilities

### New Capabilities

- `api-key-authorization`: which requests need the key, how a missing or wrong key is
  answered, that the health endpoints stay open, and that the key never leaves the
  configuration.

### Modified Capabilities

None. `research-api` keeps its endpoints, status codes and bodies: the key is a condition in
front of them, not a change of their contract.

## Impact

- New module `app/core/security.py`; `app/main.py` mounts the versioned router with the
  dependency; the test modules of this change.
- No new dependency, no `uv.lock` change, no migration.
- A deployment without `API_KEY` set stops answering the research endpoints — deliberately:
  the service fails closed instead of silently accepting anonymous writes.
- The health endpoints and the OpenAPI document keep their current answers; Swagger UI gains
  the `X-API-Key` header field on the research endpoints.
