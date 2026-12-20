# Proposal

## Why

The provider can return model-selected tool calls and the Movie Data service can search TMDB, but nothing validates and connects them. This change proves the first bounded, server-controlled tool round trip for CAP-001 without changing the public search API.

## What Changes

- Add an internal Movie Research execution service that accepts a question, offers only `search_movies`, validates a model-selected call, executes at most one search, returns its normalized result under the matching call ID, and obtains a final model response.
- Permit a direct final model response with no tool call. Reject unsupported tools, malformed arguments, excess calls or rounds, and provider or movie-data failures with safe categorized errors.
- Bound this slice to at most two model generations and one TMDB request, with finite call deadlines and output limits; verify it deterministically with the existing fake provider and mocked movie data.
- Out of scope: a public question/answer endpoint, details and similar-film tools, multi-tool loops, grounded source claims, trace, usage/cost reporting, database persistence, and a live paid provider call or production release.

## Capabilities

### New Capabilities

- `movie-tool-execution`: Server-controlled, bounded execution of model-selected Movie Data tools for later Movie Research responses.

### Modified Capabilities

None. The provider contract, movie-data operations, and published HTTP routes keep their current requirements.

## Impact

- Layer: `research`; offline tests and development documentation. No `api`, `db`, `auth`, or deployment behavior changes.
- Add one service module using `LLMProvider` and `MovieDataService`; reuse existing provider-neutral tool types and safe errors.
