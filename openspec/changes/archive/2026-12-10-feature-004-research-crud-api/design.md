# Design

## Context

`feature-003` left the `research` table, the model, the engine and the session dependency in
place, and `feature-002` left a mounted health router, a settings object with
`API_V1_PREFIX` and a test suite that runs without a database. What is missing is everything
between an HTTP request and a row: schemas, a repository, a service and the versioned router.

The environment shapes the testing decision again: there is still no test database — it
arrives with `feature-007` — and `docs/MVP_0.1.md` §11 asks for a local PostgreSQL container
that does not exist yet. The suite of this change therefore cannot insert into the real
schema. It has to prove the HTTP contract, the business rules and the queries without one.

## Goals / Non-Goals

**Goals**

- The four endpoints of `docs/MVP_0.1.md` §7.2–7.5, mounted under the configured prefix.
- A page contract that stays stable for clients: `items`, `total`, `limit`, `offset`.
- Input validation with a readable `422` before anything reaches the database.
- The layering `AGENTS.md` §3 fixes: the router knows HTTP, the service knows rules, the
  repository knows SQLAlchemy.
- Bounds for `limit` and `offset`, published as a spec instead of implied by code.

**Non-Goals**

- The API key (`feature-005`) and the structured error body (`feature-006`).
- Any status other than `created`, any execution of the research task, any AI or search.
- The isolated test database and the cross-cutting suite (`feature-007`).
- Changing the table: the model already matches `docs/MVP_0.1.md` §6, so this change ships no
  migration.

## Decisions

**The versioned router is aggregated and mounted once.**

`app/api/v1/router.py` builds an `APIRouter` that includes the research router, and
`app/main.py` mounts it with `settings.api_v1_prefix`. The health router stays mounted at the
root, as `service-health` already requires.
*Alternative:* put the prefix on every route. Rejected — the prefix would be duplicated in
several places and could drift from the setting the health tests already rely on.

**The router builds the service, the service owns the rules, the repository owns the SQL.**

The chain is `get_session` → `ResearchRepository(session)` → `ResearchService(repository)`,
composed by FastAPI dependencies in the API module. The repository is the only module that
touches a `Session`.
*Alternative:* let the service use the session directly. Rejected — `AGENTS.md` §3 forbids it,
and the repository is exactly the seam that lets the service be tested without a database.

**The repository commits; the service never sees a session.**

`create` and `delete` commit before returning, so a service method corresponds to one
completed transaction. `get_session` keeps closing the session and rolling back on failure.
*Alternative:* commit in the router or in a middleware. Rejected — the transport layer must
not decide when a business operation ends.

**A missing record is `None` in the service and `404` in the router.**

`ResearchService.get` and `.delete` return `None` or `False` when the record does not exist;
the router turns that into `HTTPException(404)`. The service therefore stays independent of
FastAPI.
*Alternative:* raise `HTTPException` in the service. Rejected — it would tie the business layer
to the transport, which the next stage (a worker calling the same service) would have to undo.

**Request and response schemas are separate models.**

`ResearchCreate` validates the body: the title and the task are stripped, non-blank and
bounded (255 characters for the title). `ResearchRead` is built from the ORM object with
`from_attributes`. `ResearchList` carries `items`, `total`, `limit` and `offset`.
*Alternative:* one model for both directions. Rejected — a client must not be able to send an
identifier, a status or a timestamp, and the response must not echo whatever was sent.

**`limit` is bounded 1..100 with a default of 20, `offset` is non-negative with a default
of 0.**

These are the values the spec publishes, which settles the last open question of
`AGENTS.md` §9. A parameter outside the bounds is a `422`, like any other invalid input.
*Alternative:* clamp the value silently. Rejected — a client that asked for 5000 records would
believe it received them, and a typo would be invisible.
*Alternative:* leave the bounds to the client. Rejected — an unbounded `limit` is a way to ask
the database for the whole table.

**The list is ordered by creation time, newest first, with the identifier as a tiebreaker.**

`ORDER BY created_at DESC, id DESC` keeps the page stable when two records share a timestamp,
which a fast sequence of creates can produce.
*Alternative:* order by `created_at` alone. Rejected — pages could overlap or skip a record
when the timestamps tie.

**A malformed identifier is a `422`, an unknown one is a `404`.**

The path parameter is typed as `uuid.UUID`, so a value that is not a UUID fails validation
before the repository is asked. A well-formed identifier that matches nothing is a `404`.
*Alternative:* answer `404` for both. Rejected — it would hide a client bug behind the same
answer as a legitimate miss, and FastAPI would have to be worked around to do it.

**The suite proves the contract without PostgreSQL.**

The endpoint tests override the service dependency with an in-memory fake and assert status
codes, bodies, the envelope and the pagination bounds. The repository tests run real
SQLAlchemy statements against an in-memory SQLite table built from the model's columns, with
the PostgreSQL-only check constraints left out. Validation rules and the real DDL stay covered
by the model and migration tests of `feature-003`.
*Alternative:* wait for the test database of `feature-007`. Rejected — the change would ship
without any test of its endpoints, which `AGENTS.md` §9 forbids.
*Alternative:* give the service a fake session. Rejected — the point of the repository tests is
to execute SQL, and a fake session would test nothing but the mock.

**Error bodies stay the FastAPI default for now.**

`feature-006` owns the structured error shape, so the tests of this change assert status codes
and successful bodies, never an error body. The `422` and `404` answers will change shape
once that contract exists, without changing this change's scenarios.

## Risks / Trade-offs

- **The SQLite mirror of the table can drift from the model.** It is built from
  `Research.__table__` at test time rather than written by hand, and the migration parity test
  of `feature-003` guards the real schema; `feature-007` replaces the mirror with the real
  test database.
- **Two queries serve one page** — a count and a page. Acceptable at MVP scale; a client asking
  for `total` is part of the published contract.
- **Offset pagination degrades on large tables.** Accepted for this stage; the envelope leaves
  room for cursor pagination later without breaking clients.
- **The endpoints are open until `feature-005`.** Anyone who can reach the service can create
  and delete records; the stage sequence puts the key check immediately after this change.
- **`422` responses are not yet a contract.** A client that parses the current error body will
  have to adapt once `feature-006` lands.
