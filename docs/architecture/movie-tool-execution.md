# Movie tool execution — internal service contract

**Status:** internal service, implemented by `feature-024-movie-llm-tool-execution`. No public
route uses it yet; `POST /api/v1/movie-research` remains the title-search contract of
[`docs/api-contract.md`](../api-contract.md).

**Module:** `app/services/movie_tool_execution.py`

## Interface

- `MovieToolExecutionService(provider, movie_data, *, model, max_output_tokens=500,
  temperature=None)` — takes an `LLMProvider` (the scripted fake in tests, the polza adapter
  in production) and a `MovieDataService` (mocked transport in tests).
- `execute(question) -> MovieToolExecutionResult(text, candidates)` — runs one bounded round.
  `text` is the final model text; `candidates` is the tuple of full `MovieSummary` values the
  one search returned, in provider order (empty for a direct answer).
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
| Tools offered | only `search_movies` |
| Selected calls | exactly one; two or more in the first response, or any call in the second, is `limit_reached` |
| Raw arguments | at most 4096 bytes UTF-8, strict JSON object without `NaN`/`Infinity` |
| Argument fields | exactly `title` and optional `year` (`extra="forbid"`, strict types) |
| Title | 1–255 characters after trimming |
| Year | strict integer 1000 through 9999; omitted when absent (explicit `null` is rejected) |
| Model generations | at most 2 per invocation |
| Output tokens | at most 500 per generation (the service caps the configured value) |
| Movie-data requests | at most 1 TMDB `search_movie` request |
| Model deadline | at most 10 seconds per call (clamped by the factory) |
| Movie-data deadline | at most 5 seconds per call (clamped by the factory) |
| Network deadlines | at most 25 seconds in total (2 × 10 + 5) |
| Retries | none |
| Tool result to the model | `movie_id`, title snippet of at most 200 characters, `release_date`; `overview` omitted |

## Fixed tool declaration

`search_movies`, described as `Search films by title, with an optional release year.`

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

## Fixed system instruction

```text
You help answer questions about films. When the question needs movie data, call the search_movies tool with a film title and an optional release year. Do not invent films or facts. Answer from the returned data, or answer directly when no lookup is needed.
```

The question only becomes the user message; the model, the output limit, the temperature and
the tool list come from server configuration.

## Flow

1. Validate the question before any external call.
2. First generation with the fixed tool declaration and no continuation.
   - No tool calls: return the usable text with an empty `candidates` tuple; no TMDB request.
   - More than one call: `limit_reached`; no TMDB request.
   - One call: validate name and raw arguments before any TMDB request.
3. Execute `MovieDataService.search_movies(title, year)` once; `MovieDataError` propagates
   and no final generation is made.
4. Second generation with the same system/user messages and tool list plus the continuation:
   `LLMAssistantToolCalls` carrying the original call, then `LLMToolResult` with the same
   call identifier and the compact candidate JSON.
5. A second-round tool call is `limit_reached` without another search; blank final text is a
   safe provider `invalid_response` failure; otherwise return the final text and the
   observed candidates.

## Tool result sent to the model

The compact JSON carries only normalized candidate IDs, bounded title snippets and release
dates; the full candidates stay in the service result. No candidates is `{"results":[]}`.

```json
{"results":[{"movie_id":603,"title":"The Matrix","release_date":"1999-03-31"},{"movie_id":604,"title":"The Matrix Reloaded","release_date":"2003-05-15"}]}
```

## Example (matches `tests/test_movie_tool_execution.py`)

Question: `Which film is about a hacker learning the truth?`

First model response: one call `call_1`, name `search_movies`, raw arguments
`{"title":"The Matrix","year":1999}`. TMDB receives `GET /search/movie` with
`query=The Matrix`, `primary_release_year=1999`, `include_adult=false`, `page=1` and
`language=en-US`.

Normalized candidates:

- `MovieSummary(movie_id=603, title="The Matrix", release_date="1999-03-31",
  overview="A hacker learns the truth.")`
- `MovieSummary(movie_id=604, title="The Matrix Reloaded", release_date="2003-05-15",
  overview="Neo returns.")`

Tool result JSON: the exact compact JSON above. The second model response is
`The Matrix (1999) is about a hacker learning the truth.`; the service returns that text with
those two `MovieSummary` candidates (including their `overview` values).

Direct answer example: the same question returns
`The Matrix (1999) is about a hacker learning the truth.` with no tool call, no TMDB request
and an empty `candidates` tuple.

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
