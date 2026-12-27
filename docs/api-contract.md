# API Contract

This page describes what a client receives from the service: the conventions, the successful
answers and the one error envelope. It is the published view for clients; the normative
behavior is specified by the OpenSpec capabilities linked at the end of each section.

## Conventions

- Every answer is JSON, encoded as UTF-8, including every error answer.
- All endpoints under `/api/v1` require the API key in the `X-API-Key` header. A missing or
  wrong key answers `401`. The health endpoints sit at the root and need no key.
- Research identifiers are UUIDs; TMDB `movie_id` values are positive integers.
  Timestamps are UTC and serialized as ISO-8601 with a `Z` suffix, for example
  `2026-12-12T09:30:00.123456Z`.
- At this stage a research record always has the status `created`.

## Successful answers

### A research record

`POST /api/v1/research` answers `201`, and `GET /api/v1/research/{id}` answers `200`, with the
stored record:

```json
{
  "id": "6f1a3c1e-6f4a-4c3e-9a0e-2b7d3f5c8a11",
  "title": "History of Prague",
  "task": "Research the history of Prague",
  "status": "created",
  "created_at": "2026-12-12T09:30:00.123456Z",
  "updated_at": "2026-12-12T09:30:00.123456Z"
}
```

The create body carries a non-blank `title` of at most 255 characters and a non-blank `task`.
A body that breaks those rules answers `422` and stores nothing.

### A page of records

`GET /api/v1/research` answers `200` with the page, the total number of stored records and the
page bounds the service applied. Records are sorted from the newest creation time to the
oldest.

```json
{
  "items": [
    {
      "id": "6f1a3c1e-6f4a-4c3e-9a0e-2b7d3f5c8a11",
      "title": "History of Prague",
      "task": "Research the history of Prague",
      "status": "created",
      "created_at": "2026-12-12T09:30:00.123456Z",
      "updated_at": "2026-12-12T09:30:00.123456Z"
    }
  ],
  "total": 1,
  "limit": 20,
  "offset": 0
}
```

`limit` lies between 1 and 100 and defaults to 20; `offset` is not negative and defaults to 0.
A value outside those bounds answers `422`.

### A deleted record

`DELETE /api/v1/research/{id}` answers `204` with no body. A record that does not exist
answers `404`.

### Movie candidates

`POST /api/v1/movie-research` searches movie candidates by title and answers `200` with up to
ten candidates in the provider's order:

```json
{
  "items": [
    {
      "movie_id": 603,
      "title": "The Matrix",
      "release_date": "1999-03-31",
      "overview": "A hacker learns the truth."
    },
    {
      "movie_id": 604,
      "title": "The Matrix Reloaded",
      "release_date": "2003-05-15",
      "overview": "Neo returns."
    }
  ]
}
```

The request body is `{"title": "The Matrix", "year": 1999}`: `title` is a non-blank string of
at most 255 characters (surrounding spaces are trimmed), `year` is an optional integer from
1000 through 9999 — omitting it, or sending `null`, searches by title alone — and any other
field answers `422`. The route is the title-search mode only: it returns candidates and never
chooses a film or presents a generated answer. `release_date` and `overview` stay `null` when
movie data does not report them, and no match answers `{"items": []}`.

### Movie answers

`POST /api/v1/movie-research/query` answers a free-form question about films with `200`:

```json
{
  "answer": "The Matrix (1999) is about a hacker learning the truth.",
  "sources": [
    {
      "tool": "search_movies",
      "movie_id": 603,
      "title": "The Matrix",
      "release_date": "1999-03-31"
    },
    {
      "tool": "search_movies",
      "movie_id": 604,
      "title": "The Matrix Reloaded",
      "release_date": "2003-05-15"
    }
  ],
  "trace": [
    {
      "sequence": 1,
      "kind": "request",
      "outcome": "started",
      "duration_ms": null,
      "tool_name": null
    },
    {
      "sequence": 2,
      "kind": "model",
      "outcome": "completed",
      "duration_ms": 2417,
      "tool_name": null
    },
    {
      "sequence": 3,
      "kind": "tool",
      "outcome": "completed",
      "duration_ms": 380,
      "tool_name": "search_movies"
    },
    {
      "sequence": 4,
      "kind": "model",
      "outcome": "completed",
      "duration_ms": 1893,
      "tool_name": null
    },
    {
      "sequence": 5,
      "kind": "completion",
      "outcome": "completed",
      "duration_ms": 4712,
      "tool_name": null
    }
  ],
  "usage": {
    "duration_ms": 4712,
    "model_calls": 2,
    "tool_calls": 1,
    "input_tokens": 1436,
    "output_tokens": 210
  }
}
```

The request body is `{"query": "Which film is about a hacker learning the truth?"}`: `query`
is a non-blank string of at most 500 characters (surrounding spaces are trimmed) and any
other field answers `422` before a model or movie-data call starts. The answer is the final
model text in the language of the question, and `sources` is a flat ordered list with one
entry per movie the executed tools actually returned — `tool` is one of `search_movies`,
`get_movie_details`, `get_similar_movies`, `movie_id` is a positive integer, `release_date`
is `null` when movie data does not report it. A call that returns no movies contributes no
entry, and a direct answer without a tool call answers `"sources": []`. The server builds
`sources` programmatically from the observed data, so a film the tools never returned cannot
appear in them. One request is bounded: at most four model generations, three tool calls and
45 seconds in total; a request that exceeds any budget answers `503` below.

`trace` is the sanitized record of the bounded execution: an ordered array with the
request event, one event per started model generation and executed movie-tool call, and the
completion event, in execution order. Each event carries `sequence` (a one-based integer),
`kind` (`request`, `model`, `tool` or `completion`), `outcome` (`started` or `completed`),
`duration_ms` (nonnegative measured milliseconds, `null` for the request start) and
`tool_name` (the executed tool on tool events, `null` otherwise). The trace never contains
the question, the answer, model arguments, tool results, movie facts, provider call IDs or
any upstream detail.

`usage` reports the observed work of the same request: `duration_ms` from the accepted
request to the final text, `model_calls` and `tool_calls` counting started external
attempts, and `input_tokens` / `output_tokens` summing the provider-reported counts of
every completed generation. A token total is `null` when any completed generation omits or
invalidates that count — an observed zero stays zero, and an unknown value is never
replaced by one. A failed request never reaches this shape: it answers the fixed `503`
envelope below, with no `trace` or `usage` in the error body. The `cost` field is not part
of this answer yet; it arrives as an additive field in a later stage and will never replace
`answer` or `sources`.

### Math Tutor exercise sessions

When `MATH_TUTOR_ENABLED=true`, the API-key-protected direct Math Tutor API offers
`POST /api/v1/math-tutor/sessions` (`201`),
`GET /api/v1/math-tutor/sessions/{id}` (`200`), and
`POST /api/v1/math-tutor/sessions/{id}/messages` (`200`). Creation returns a generated
exercise, safe session snapshot and independent `session_token`; later requests require
that token in `X-Math-Session-Token`. A message submits a step, requests a bounded hint,
or asks a free question. Free questions currently receive a fixed, labelled fallback;
there is no model call. The feature is off by default and returns `404` when disabled.

The [Math Tutor API contract](capabilities/math-tutor/api-contract.md) gives the exact
bodies, limits and recovery behavior. The [normative Math Tutor session spec](../openspec/specs/math-tutor-session-api/spec.md)
defines the implemented direct API behavior.

### Health

`GET /health` answers `200` and does not touch any dependency:

```json
{"status": "ok"}
```

`GET /health/ready` probes the database:

```json
{"status": "ready", "database": "connected"}
```

When the service is not ready it answers `503` with the same status body, where `database` is
`unavailable` or `not_configured`:

```json
{"status": "not_ready", "database": "unavailable"}
```

The readiness answer is a status report, not an error answer: it keeps this body instead of
the envelope below, because load balancers and orchestrators parse it.

## Error answers

Every failed answer of the service, apart from the readiness `503`, uses one envelope:

```json
{
  "error": {
    "code": "not_found",
    "message": "Research not found"
  }
}
```

- `code` — a stable machine-readable string from the table below.
- `message` — a human-readable sentence; a fixed sentence for `500` and `503`.
- `details` — present only when the failure has field-level reasons, as in a `422`.

| HTTP | `code` | Meaning |
|---|---|---|
| `400` | `bad_request` | The request body could not be parsed as JSON |
| `401` | `unauthorized` | The `X-API-Key` header is missing, wrong, or the service has no key configured |
| `404` | `not_found` | The record or the route does not exist |
| `422` | `validation_error` | The JSON body or the query or path parameters break the schema |
| `500` | `internal_error` | An unexpected failure; the details stay in the server log |
| `503` | `service_unavailable` | A dependency — the database or the movie-data provider — cannot be reached, does not answer within the time bound, or is disabled |
| — | `http_error` | A status without a dedicated code, for example `405` |

### `400` — the body is not JSON

```json
{"error": {"code": "bad_request", "message": "Malformed request body"}}
```

### `401` — the key is missing or wrong

```json
{"error": {"code": "unauthorized", "message": "Invalid or missing API key"}}
```

### `404` — the record does not exist

```json
{"error": {"code": "not_found", "message": "Research not found"}}
```

An unknown route answers the same code with the router's sentence.

### `422` — a field breaks the schema

```json
{
  "error": {
    "code": "validation_error",
    "message": "Request validation failed",
    "details": [
      {"field": "title", "message": "title must not be blank"}
    ]
  }
}
```

`details` carries one entry per invalid value. `field` is the path of the value without the
request-location prefix, for example `title`, `limit` or `research_id`. The entries never
repeat the received value.

### `500` — an unexpected failure

```json
{"error": {"code": "internal_error", "message": "Internal server error"}}
```

The traceback and the exception text are written to the server log only.

### `503` — the database cannot be reached or does not answer within the time bound

```json
{"error": {"code": "service_unavailable", "message": "Service temporarily unavailable"}}
```

The same answer is given when the database accepts the connection but a statement of the
request does not complete within the time bound, and when no pooled connection can be
acquired in time.

No driver message, host name or connection string reaches the client.

### `503` — the movie-data provider cannot be used

```json
{"error": {"code": "service_unavailable", "message": "Service temporarily unavailable"}}
```

`POST /api/v1/movie-research` answers this when movie data is disabled or the provider call
fails: rejected credentials, rate limiting, timeout, transport or upstream error, or a
response that cannot be normalized. `POST /api/v1/movie-research/query` answers the same
envelope when the LLM or movie data is disabled, when the model or movie-data call fails,
or when the execution budgets (four generations, three tool calls, 45 seconds) are
exhausted. No upstream body, provider URL, token, raw model arguments or exception text
reaches the client.

### What an error never contains

No stack trace, exception class or message, SQL statement, connection string, host name, file
path or API key. A client can log an error body as it is.

## Normative specifications

| Subject | Spec |
|---|---|
| Research endpoints, bodies, validation and pagination | [`openspec/specs/research-api/spec.md`](../openspec/specs/research-api/spec.md) |
| Movie Research search route, Q&A route, candidates, answers and their `503` behavior | [`openspec/specs/movie-research-api/spec.md`](../openspec/specs/movie-research-api/spec.md) |
| Math Tutor direct sessions, tokens, steps, hints and fallback | [`openspec/specs/math-tutor-session-api/spec.md`](../openspec/specs/math-tutor-session-api/spec.md) |
| Error envelope, code mapping, validation details, no-internals rule | [`openspec/specs/error-contract/spec.md`](../openspec/specs/error-contract/spec.md) |
| Health endpoints and readiness bodies | [`openspec/specs/service-health/spec.md`](../openspec/specs/service-health/spec.md) |
| API key protected endpoints | [`openspec/specs/api-key-authorization/spec.md`](../openspec/specs/api-key-authorization/spec.md) |

The OpenAPI document served at `/openapi.json`, and the Swagger UI at `/docs`, are generated
from the application and show the same routes and schemas.
