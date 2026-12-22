# Movie Research — Product Vision

**Product:** CAP-001 · **Track:** Product · **Status:** v0.1 API live; final v0.1 acceptance open

## User problem

Someone exploring a film wants a concise answer to a natural-language question, with enough source context to tell which film facts support it. A title alone may be ambiguous, and provider data may be incomplete. The service should make those limits visible instead of inventing facts or silently choosing a film.

## Core experience

An external client can search by title and optional year, then ask a question about a film, similar films, or a comparison. Movie Research uses bounded, model-selected tools to retrieve film data and returns an answer in the question's language with the movies actually returned by those tools as sources. Empty and ambiguous results receive clear treatment. The REST API remains usable without the demo UI.

## Current product and next step

The v0.1 title-search and Q&A routes are live. Q&A returns `answer`, `sources`, and safe observable `trace` and `usage`; it does not yet publish a cost field. Cost work and final v0.1 acceptance remain. The proposed v0.2 React demo adds a browser view and controlled tester access after its gateway and release gates are met. The UI is a separate client of the API, not the source of the movie contract.

The product uses TMDB film data and the shared LLM provider. It does not own general Research records, a saved film library, personal recommendations, or a general web research engine in v0.1.

## Success and source of truth

Success means a user can get useful, grounded film answers, inspect their movie sources, and understand when facts are missing. Check this with the [v0.1 acceptance backlog](cap-001-movie-research-v0.1-backlog.md), controlled live requests, and regression tests. The [v0.2 UI backlog](cap-001-movie-research-v0.2-ui-backlog.md) owns the browser plan. The published [API contract](../../api-contract.md) and [OpenSpec capability](../../../openspec/specs/movie-research-api/spec.md) define current behavior; this vision does not add requirements to them.
