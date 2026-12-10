# Proposal

## Why

The service can store a research task, but nothing can reach that storage: there is no
schema, no repository, no service and no endpoint under `/api/v1`. The product of MVP 0.1 is
a REST API, so this change is where the service starts being usable by an external client —
the first four endpoints of `docs/MVP_0.1.md` §7.

## What Changes

- Add `app/schemas/research.py` — the request and response schemas of a research record: the
  create body with a required, non-blank `title` of at most 255 characters and a required,
  non-blank `task`; the full record with its identifier, status and timestamps; and the list
  envelope `{items, total, limit, offset}`.
- Add `app/repositories/research.py` — the only module that writes SQLAlchemy queries for
  the entity: create, get by identifier, list with limit and offset sorted by creation time,
  count and delete. The repository owns the commit of the session it was given.
- Add `app/services/research.py` — the business rules of the resource: create a record in the
  `created` status, read one, read a page, delete one. A missing record is reported as
  `None`, not as an HTTP error.
- Add `app/api/v1/research.py` and `app/api/v1/router.py` — the four endpoints of
  `docs/MVP_0.1.md` §7.2–7.5 and the versioned router that mounts them under the configured
  `API_V1_PREFIX`. Missing records become `404`, out-of-range pagination becomes `422`.
- Settle the last open question of `AGENTS.md` §9 in a published spec instead of in code:
  `limit` defaults to 20 and accepts 1..100, `offset` defaults to 0 and must not be negative.
- Add the tests of the change — the endpoints, the service rules and the repository queries —
  without requiring a PostgreSQL server, which does not exist for the suite yet.

**Out of scope**: the API key check (`feature-005`), the structured error body
(`feature-006`), the isolated test database and the cross-cutting suite (`feature-007`), the
Docker image (`feature-008`) and CI (`feature-009`). No status other than `created` is
introduced, nothing runs the research task, and no endpoint is protected yet.

**Affected layers**: `api`, `research`, `docs`.

## Capabilities

### New Capabilities

- `research-api`: the HTTP contract of a research task — the four endpoints, what a create
  body must carry, what a response contains, how a page is shaped and ordered, which status
  codes report a missing record, and the bounds of the pagination parameters.

### Modified Capabilities

None. The storage rules of `research-persistence`, the session rules of `database-access`, the
configuration contract and the health behavior stay exactly as the published specs describe
them: this change consumes them and adds no requirement to them.

## Impact

- New modules: `app/schemas/research.py`, `app/repositories/research.py`,
  `app/services/research.py`, `app/api/v1/research.py`, `app/api/v1/router.py` and the test
  modules of this change.
- No new dependency and no `uv.lock` change; no migration, because the `research` table
  already matches the model.
- `app/main.py` mounts the versioned router, so the OpenAPI document and Swagger UI start
  listing the four research endpoints next to the health ones.
- No existing endpoint, response shape or status code changes. The health endpoints keep
  their answers and stay outside the versioned prefix.
