# Design

## Context

`feature-004` mounted the versioned router and left it open; `feature-002` already declares
`API_KEY` as a `SecretStr` with an empty default, read from the environment or a local `.env`.
So the key itself, its storage and its masking exist — what is missing is the check in front
of the endpoints and the decision about what an empty configuration means.

`feature-006` will publish the error body, so this change must answer `401` without inventing
a shape that the next change has to break.

## Goals / Non-Goals

**Goals**

- One check in front of every versioned endpoint, added once rather than copied per route.
- `401` for a missing key, a wrong key and an unconfigured key.
- The health endpoints untouched.
- The key never observable outside the configuration.

**Non-Goals**

- Accounts, roles, JWT, scopes or per-endpoint permissions.
- The structured error body (`feature-006`).
- Key rotation at runtime — the settings are cached for the life of the process.

## Decisions

**The check is a dependency on the versioned router, not a middleware.**

`app/main.py` mounts the router with
`dependencies=[Depends(require_api_key)]`. Every route of that router is protected, a route
added later inherits the check, and the health router is mounted separately, so it stays open
without an exception list.
*Alternative:* a middleware that inspects the path. Rejected — it would duplicate the routing
rules in a string comparison and silently protect or expose whatever the prefix happens to
look like.

**The header is declared with `APIKeyHeader(auto_error=False)`.**

The dependency receives `str | None`, so a missing header reaches our own check instead of
being answered by FastAPI's validation with `422`. The declaration also puts the header into
the OpenAPI document, which gives Swagger UI its "Authorize" field.
*Alternative:* a plain `Header(...)` parameter. Rejected — no documentation integration, and a
missing value would fail validation rather than authorization.
*Alternative:* `APIKeyHeader` with `auto_error=True`. Rejected — FastAPI would raise a `403`
of its own, while `docs/MVP_0.1.md` §8 fixes `401` for a missing key.

**The comparison is constant time and works on bytes.**

`secrets.compare_digest(received.encode("utf-8"), expected.encode("utf-8"))` compares the two
values without short-circuiting on the first differing character.
*Alternative:* `==`. Rejected — it leaks the length of the common prefix to anyone who can
time the answers.
*Alternative:* `hmac.compare_digest` on `str`. Rejected — the string form refuses non-ASCII
characters, and a key is allowed to contain them.

**An empty configured key rejects everything.**

If `API_KEY` is unset or empty, every versioned request answers `401`, including one that
sends an empty header. The empty value is checked before the comparison, so an unconfigured
service can never be opened by sending nothing.
*Alternative:* treat an empty configuration as "authorization disabled", so that local
development needs no key. Rejected — it turns a missing secret in production into an open API,
and the failure would be invisible until someone abused it. A developer sets the key once in
`.env`.

**A rejected request carries no part of either value.**

The answer is `HTTPException(401, detail="Invalid or missing API key")`, with no echo of the
header and no `WWW-Authenticate` header, because there is no registered scheme for a private
key. The dependency formats nothing that came from the request, and the access log of uvicorn
does not include headers by default.
*Alternative:* include a hint such as the expected key length. Rejected — it is information
about the secret, and the client does not need it.

**The dependency takes the settings through `Depends`.**

`require_api_key(api_key: Annotated[str | None, Depends(api_key_header)], settings:
Annotated[Settings, Depends(get_settings)])` makes the expected key replaceable in a test with
`app.dependency_overrides`, without touching the environment or clearing a cache.
*Alternative:* call `get_settings()` inside the function. Rejected — the test would have to
monkey-patch the environment and clear the cache around every case.

## Risks / Trade-offs

- **A machine without `API_KEY` in its environment file sees `401` on every research call.**
  Deliberate, and documented in `README.md`; the health endpoints still answer, so the
  readiness answer shows whether the database is the problem or the key is.
- **The key is fixed for the life of the process.** `get_settings` is cached, so changing the
  key needs a restart. Acceptable at this stage; runtime rotation is a later concern.
- **`401` bodies remain the FastAPI default.** A client that parses them will adapt once
  `feature-006` publishes the error contract, exactly as with the `404` and `422` bodies.
- **One key for the whole API.** No per-client identity, so a leaked key cannot be revoked for
  one caller alone. That is the model `docs/MVP_0.1.md` §8 chose for this stage.
