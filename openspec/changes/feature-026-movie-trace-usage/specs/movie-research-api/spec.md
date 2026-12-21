# Spec Delta

## MODIFIED Requirements

### Requirement: Movie Q&A returns a grounded answer with sources

On success the service SHALL answer HTTP 200 with `answer`, the final model text in the language of the question, `sources`, a flat ordered list with one entry per movie the executed tools actually returned, and the additive `trace` and `usage` fields defined below. Each source SHALL contain `tool`, a positive integer `movie_id`, a nonblank `title`, and a nullable `release_date`. No film, identifier, or link that no executed tool returned SHALL appear. The response SHALL NOT contain a `cost` field in this change.

#### Scenario: Grounded answer
- **WHEN** the bounded execution completes after successful tool calls
- **THEN** the response carries the final answer and one source entry per returned movie, in execution order

#### Scenario: Direct answer without tools
- **WHEN** the model answers directly without selecting a tool
- **THEN** the response carries that answer with `sources: []`

#### Scenario: Empty search results
- **WHEN** an executed search returns no movies
- **THEN** the response carries no source entry for that call

#### Scenario: Source facts are absent
- **WHEN** a returned movie has no release date
- **THEN** the corresponding source keeps `release_date` `null`

## ADDED Requirements

### Requirement: Movie Q&A exposes a sanitized execution trace

An authorized successful Q&A response SHALL include `trace` as an ordered array of events. Each event SHALL have `sequence` (a one-based integer), `kind` (`request`, `model`, `tool`, or `completion`), `outcome` (`started` or `completed`), `duration_ms` (a nonnegative integer or `null`), and `tool_name` (an approved movie-tool name or `null`). The trace SHALL exclude prompts, answers, raw arguments, tool results, movie facts, provider call IDs, secrets, and chain-of-thought.

#### Scenario: Direct answer trace
- **WHEN** an authorized Q&A request succeeds without a movie-tool call
- **THEN** the trace contains request start, one model event, and completion in strictly increasing sequence order, with no tool event

#### Scenario: Multi-round trace
- **WHEN** an authorized Q&A request succeeds after two approved movie-tool calls
- **THEN** the trace contains each model and tool event once in observed order, with tool names from the approved allowlist and measured operation durations

### Requirement: Movie Q&A reports observed usage with unknown values intact

An authorized successful Q&A response SHALL include `usage` with nonnegative integer `duration_ms`, `model_calls`, and `tool_calls`, plus nullable nonnegative integer `input_tokens` and `output_tokens`. Call counts SHALL count started external attempts. Token totals SHALL sum provider-reported values only when that count is known for every completed generation; otherwise that total SHALL be `null`. A reported zero SHALL remain zero.

#### Scenario: Fully reported usage
- **WHEN** every completed generation reports input and output tokens
- **THEN** the response totals match the observed generations and executed tools, and token totals equal the sums of provider counts

#### Scenario: Incomplete provider usage
- **WHEN** one completed generation omits its input-token count but every generation reports output tokens
- **THEN** `input_tokens` is `null`, `output_tokens` is the reported sum, and call and duration metrics remain present

#### Scenario: Failure keeps the existing error body
- **WHEN** a Q&A execution fails after some operations were observed
- **THEN** the client still receives only the published safe HTTP 503 error envelope, with no `trace` or `usage` fields in that error body
