# Movie tool execution — internal service contract

**Status:** internal service, extended by `feature-025-movie-research-qa-api` from the
one-search round of `feature-024-movie-llm-tool-execution` to the bounded multi-round loop
over the three approved tools. The public Q&A route of `feature-025` consumes it;
`POST /api/v1/movie-research` remains the title-search contract of
[`docs/api-contract.md`](../api-contract.md).

**Module:** `app/services/movie_tool_execution.py`

## Interface

- `MovieToolExecutionService(provider, movie_data, *, model, max_output_tokens=500,
  temperature=None)` — takes an `LLMProvider` (the scripted fake in tests, the polza adapter
  in production) and a `MovieDataService` (mocked transport in tests).
- `execute(question) -> MovieToolExecutionResult(text, sources)` — runs the bounded loop.
  `text` is the final model text; `sources` is the ordered tuple of `MovieToolSource(tool,
  movie_id, title, release_date)` values, one per movie the executed tools actually
  returned, in execution order (empty for a direct answer; a call that returns no movies
  contributes no entry).
- `create_movie_tool_execution(settings)` — builds the real provider and movie-data clients
  from `Settings` with clamped deadlines, owns both clients and returns the service;
  `close()` or `with service:` closes both.
- `MovieToolExecutionError` — fixed safe categories `invalid_question`, `invalid_tool_call`
  and `limit_reached`; categorized `LLMProviderError` and `MovieDataError` failures propagate
  unchanged.

## Limits

| Limit | Value |
|---|---|
| Question | 1–500 characters after trimming; non-string, blank or longer is `invalid_question` |
| Tools offered | only `search_movies`, `get_movie_details`, `get_similar_movies` |
| Selected calls | exactly one per generation; two or more in one response is `limit_reached` |
| Raw arguments | at most 4096 bytes UTF-8, strict JSON object without `NaN`/`Infinity` |
| Search arguments | exactly `title` and optional `year` (`extra="forbid"`, strict types) |
| Title | 1–255 characters after trimming |
| Year | strict integer 1000 through 9999; omitted when absent (explicit `null` is rejected) |
| Identifier arguments | exactly `movie_id`, a strict integer of at least 1 |
| Model generations | at most 4 per invocation |
| Executed tool calls | at most 3 per invocation (the explicit guard of the structural bound: one call per generation, final generation reserved for the answer) |
| Total deadline | 45 seconds of wall clock per invocation on a monotonic clock; a remaining time that cannot cover the next call's clamp stops the loop first |
| Output tokens | at most 500 per generation (the service caps the configured value) |
| Model deadline | at most 10 seconds per call (clamped by the factory) |
| Movie-data deadline | at most 5 seconds per call (clamped by the factory) |
| Retries | none |
| Search/similar tool result | `movie_id`, title snippet of at most 200 characters, `release_date`; at most 10 entries; `overview` omitted |
| Details tool result | the film's identifiers and bounded facts: title snippet of at most 200 characters, `release_date`, `runtime`, `rating`, `vote_count`, `overview` snippet of at most 500 characters, at most 10 `genres` and 10 `directors` |

The raw network deadlines of a full budget (4 × 10 s model + 3 × 5 s TMDB) would sum to 55
seconds; the 45-second total deadline stops such a request before it starts a call it cannot
finish.

## Fixed tool declarations

- `search_movies` — `Search films by title, with an optional release year.`
- `get_movie_details` — `Get one film's reported facts by its movie identifier.`
- `get_similar_movies` — `Get similar-film suggestions for one movie identifier.`

```json
{
  "type": "object",
  "properties": {
    "title": {"type": "string", "minLength": 1, "maxLength": 255},
    "year": {"type": "integer", "minimum": 1000, "maximum": 9999}
  },
  "required": ["title"],
  "additionalProperties": false
}
```

```json
{
  "type": "object",
  "properties": {"movie_id": {"type": "integer", "minimum": 1}},
  "required": ["movie_id"],
  "additionalProperties": false
}
```

## Fixed system instruction

```text
You help answer questions about films using the provided movie tools: search_movies to find films by title, get_movie_details for one film's facts, and get_similar_movies for similar-film suggestions. Answer in the language of the question. Use only the facts the tools returned: do not invent films, titles, identifiers, facts or links, and state unknown facts as unknown. Explain at most three similar films. Compare at most two films, and only from retrieved facts. Link only the movie identifiers the tools returned. Select at most one tool call per response, or answer directly with final text when no lookup is needed.
```

The question only becomes the user message; the model, the output limit, the temperature and
the tool list come from server configuration. The grounding rules are enforced twice: by
this instruction, and by construction — the `sources` are built programmatically from the
executed tools' returned values, so a hallucinated film cannot appear in them.

## Flow

1. Validate the question before any external call; start the 45-second monotonic deadline.
2. Each generation runs with the fixed tool declarations and the continuation of every
   earlier round.
   - No tool calls: return the usable text with the sources collected so far; no TMDB
     request when nothing ran.
   - More than one call: `limit_reached`; no TMDB request.
   - One call: stop safely before it when the generation, call-count or remaining-time
     budget is exhausted; otherwise validate the name and raw arguments before any TMDB
     request.
3. Execute the validated call (`search_movies(title, year)`, `get_movie_details(movie_id)`
   or `get_similar_movies(movie_id)`); `MovieDataError` propagates and no further generation
     is made.
4. Append to the continuation: `LLMAssistantToolCalls` carrying the original call, then
   `LLMToolResult` with the same call identifier and the compact tool-result JSON. Extend
   the sources with one entry per movie the call returned.
5. Repeat until the model returns usable final text (blank final text is a safe provider
   `invalid_response` failure) or a budget stops the loop with `limit_reached`.

## Tool results sent to the model

The compact JSON carries only normalized, bounded facts; the full provider facts stay in the
movie-data service. No results is `{"results":[]}`.

```json
{"results":[{"movie_id":603,"title":"The Matrix","release_date":"1999-03-31"},{"movie_id":604,"title":"The Matrix Reloaded","release_date":"2003-05-15"}]}
```

The details result carries one film's bounded facts:

```json
{"movie_id":603,"title":"The Matrix","release_date":"1999-03-31","runtime":136,"rating":8.2,"vote_count":25000,"overview":"A hacker learns the truth.","genres":["Science Fiction"],"directors":["Lana Wachowski"]}
```

## Example (matches `tests/test_movie_tool_execution.py`)

Question: `Which film is about a hacker learning the truth?`

A full budget-sized script: the first model response selects `call_1`, name
`search_movies`, raw arguments `{"title":"The Matrix","year":1999}`. TMDB receives
`GET /search/movie` with `query=The Matrix`, `primary_release_year=1999`,
`include_adult=false`, `page=1` and `language=en-US`. The second response selects `call_2`,
name `get_movie_details`, raw arguments `{"movie_id":603}` — TMDB receives
`GET /movie/603?append_to_response=credits`. The third response selects `call_3`, name
`get_similar_movies` — TMDB receives `GET /movie/603/similar?page=1`. The fourth response is
final text; the service returns that text with the sources of every observed movie in
execution order: the two search candidates, the details film, and the two similar-film
suggestions.

One-round example: the first model response selects `call_1`, name `search_movies`, raw
arguments `{"title":"The Matrix","year":1999}`; the second response is
`The Matrix (1999) is about a hacker learning the truth.`; the service returns that text
with the two search sources.

Direct answer example: the same question returns
`The Matrix (1999) is about a hacker learning the truth.` with no tool call, no TMDB
request and an empty `sources` tuple.

## Safe failures

- `MovieToolExecutionError` fixed messages: `The movie research question is invalid`
  (`invalid_question`), `The model selected an invalid movie tool call` (`invalid_tool_call`),
  `The movie research execution limit was reached` (`limit_reached`).
- `LLMProviderError` categories propagate as defined in `app/core/llm.py`; blank final text
  raises `invalid_response` (`The LLM provider returned a response that cannot be used`).
- `MovieDataError` categories propagate as defined in `app/services/movie_data.py`.
- Exception messages never carry raw arguments, full prompts, upstream bodies, request URLs,
  host names, credentials or stack traces.

## Factory and cleanup

`create_movie_tool_execution(settings)` copies the settings with
`llm_timeout_seconds = min(settings.llm_timeout_seconds, 10)` and
`tmdb_timeout_seconds = min(settings.tmdb_timeout_seconds, 5)` and builds the provider first.
If the movie-data client cannot be built (including a disabled `TMDB_ENABLED`), the provider
is closed and the original safe error is raised; a disabled `LLM_ENABLED` raises
`LLMProviderError(UNAVAILABLE)` before any movie-data client exists. The returned service
closes both clients through `close()` or a context manager.

The contract is verified offline by `tests/test_movie_tool_execution.py`; the full suite runs
against the disposable PostgreSQL container of `docker/compose.test.yml`.
