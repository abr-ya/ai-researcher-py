# CAP-001 — Movie Research v0.1: Product Backlog

**Status:** Approved first Product Track MVP. M1–M3 are complete through `feature-022` and `feature-023`, and the internal model-selected tool execution slice `feature-024` is complete; the remaining M4 work is proposed.

**Prepared:** 2026-12-19

## Purpose and project fit

Movie Research is the approved first Product Track MVP. Its intended capability accepts a question about a film, obtains film data from TMDB, and uses an LLM to choose allowed movie tools and produce an answer grounded in returned data. A successful demonstration would be available through the REST API and Swagger or curl. The full question-and-answer capability described here is planned; only title search is public today. The internal TMDB data slice is specified in `../../openspec/specs/movie-data/`; the public title-search route is specified in `../../openspec/specs/movie-research-api/`; and the first LLM tool execution slice is complete in `../../openspec/changes/archive/2026-12-20-feature-024-movie-llm-tool-execution/` and specified by `../../openspec/specs/movie-tool-execution/`.

The repository's [roadmap](../ROADMAP.md) defines a general Research Agent: MVP 0.1 is complete; MVP 0.2 adds the first LLM response; MVP 0.3 adds search and citations; MVP 0.4 adds background work. The [MVP 0.2 backlog](../MVP_0.2_BACKLOG.md) and [current specifications](../../openspec/specs/) take precedence over this proposal. The [architecture audit](../architecture/architecture-audit-backlog.md) and [coordination plan](../architecture/parallel-development-plan.md) describe the proposed integration decision. The [deployment report](../reports/automatic-deployment-completion-2026-12-19.md) and [runbook](../ci-cd/deployment.md) describe the existing release path.

The Product Track has independent versioning: CAP-001 v0.1 is current; the proposed v0.2 demo UI follows it, then English Tutor MVP 0.1. CAP-001 need not wait for completion of Platform MVP 0.3; its specific platform dependencies must be identified by the audit and H2 decision. The original external CAP specification is not present in this repository, so detailed acceptance criteria here require OpenSpec review before implementation. The full CAP-001 scope is split into sequential OpenSpec changes: `feature-022-movie-data-tools` covers the internal TMDB data slice, while later changes will specify and implement the public movie route and LLM orchestration. Assign each later change the next unused repository ID and write its behavior and API spec deltas before implementation. `CAP-001` is a product label; `MOV-xxx` labels below are task IDs, not OpenSpec change IDs. Follow [AGENTS.md](../../AGENTS.md) and the [OpenSpec workflow](../openspec-workflow.md), including one active change at a time.

## Proposed v0.1 scope

- Search by title and optional year; show film details when available: director, runtime, genres, TMDB rating and vote count, and overview.
- Return up to three similar films with an explanation based on retrieved data; support a simple comparison of two films.
- Use actual model-selected tool calls with server validation, an allowlist, bounded execution, grounded sources, and clear handling of absent or ambiguous data.
- Expose an authorized REST contract, safe errors, request trace of observable events, usage metrics, and cost only when the values can be supported. Provide deterministic tests and a controlled remote demonstration.

Proposed exclusions: a frontend, saved history, personalization, extra film sources, vector search, multi-agent runtime, billing/payments, and a new queue or database solely for this capability. Any eventual persistence or infrastructure change needs its own design decision. A separate browser demo and protected gateway are proposed for [CAP-001 Movie Research v0.2 UI](cap-001-movie-research-v0.2-ui-backlog.md) after the v0.1 API is accepted; they do not change this stage's definition of done.

**Route decision:** CAP-001 uses `POST /api/v1/movie-research` as its own product endpoint. It does not introduce a general `/api/v1/movie/` resource: films are currently external TMDB data used by this product, not records managed through our API. The existing `POST /api/v1/research` continues to accept `{title, task}` and return a Research record with `201`. Its `X-API-Key` authorization and the published [error contract](../api-contract.md) are the compatibility baseline. The earlier `{capability, query}` plus Bearer-token example on the existing Research route is superseded. The question-and-answer mode, including its request/response schemas, success status, error cases, and candidate fields (`request_id`, `sources`, `trace`, `metrics`), still needs a spec delta before implementation. The title-search Movie Research endpoint exists; a question-and-answer mode still needs a spec delta before implementation.

## Preconditions and stages

H1 is the audit's early finding on package and API boundaries; H2 is the accepted ADR covering integration of the selected route, tool/provider interfaces, auth, configuration, and any shared dependencies. The [coordination plan](../architecture/parallel-development-plan.md) owns the sequence. A `HOLD` decision prevents integration. Independent fixture and adapter design can continue as planning, but no public route or shared Core/Research/database change is implied by H1 alone.

| Stage | Tasks | Checkpoint |
|---|---|---|
| M0 | MOV-001 | Approved scope, OpenSpec deltas, and deterministic contract examples. |
| M1 | MOV-002–003 | Mocked TMDB transport and search work independently. |
| M2 | MOV-004–005 | Details and similar-film tools work independently. |
| M3 | MOV-006–007 | `POST /api/v1/movie-research` returns a fixture-backed result from one tool under its accepted contract. |
| M4 | MOV-008–010 | Model-selected tools, grounded answers, limits, and controlled live validation. |
| M5 | MOV-011–013 | Observable trace, usage, and defensible cost. |
| M6 | MOV-014–015 | Regression, approved release, and remote acceptance. |

M1–M3 are complete; the remaining checkpoints are proposed verification order. If the combined work is too large for one OpenSpec change, split it before promotion; keep one active change at a time.

## Proposed tasks and acceptance

### M0 — Contract and fixtures

- **MOV-001 — Inventory and proposal.** Record base SHA and existing specs. Confirm one-change scope, the selected route, request and response, status/error mapping, API-key behavior, provider boundary, and safe configuration. Add proposal, design, spec deltas, tasks, and deterministic valid/invalid fixtures. H2 must approve shared integration. **Pass:** the examples can be checked against a specific OpenSpec contract; no compatibility question remains implicit.

### M1–M2 — Isolated movie data tools

- **MOV-002 — TMDB client.** Use a fixed trusted base URL and a secret supplied through settings; never put the token in source, fixtures, logs, trace, or an image. Bound deadlines and retries. Mock success, malformed responses, authorization failure, rate limiting, server failure, and timeout. Confirm provider endpoints and fields against current TMDB documentation when implementation begins. **Pass:** the transport is tested without live credentials.
- **MOV-003 — `search_movies`.** Validate nonempty title and optional year before network I/O; return stable IDs, titles, release dates, and available overviews. Distinguish empty and ambiguous results. **Pass:** a mocked title/year query proves parameters, normalized output, and invalid-input behavior.
- **MOV-004 — `get_movie_details`.** Validate a positive movie ID and return available title, runtime, TMDB rating and vote count, genres, overview, and director from credits when present. Do not invent missing fields. **Pass:** mocked normal, missing-film, partial-credits, and error cases.
- **MOV-005 — `get_similar_movies`.** Return candidates with available IDs and metadata; handle empty or partial lists. Do not present provider suggestions as proven matches. **Pass:** mocked normal, empty, invalid-ID, and provider-error cases; schemas are compatible with the approved tool allowlist.

### M3 — First HTTP result

- **MOV-006 — Public contract.** Implement `POST /api/v1/movie-research` with the validation, authorization, error mapping, and response accepted in MOV-001/H2. Verify OpenAPI and preservation of existing Research and health behavior. If incomplete, keep it in test/dev only or behind an approved disabled-by-default flag. **Pass:** valid and invalid requests match the spec and regressions pass.
- **MOV-007 — One-tool vertical slice.** Connect the approved route to search through the service layer. Return a fixture-backed film ID/title via TestClient or a safe dev environment. Do not describe a direct tool invocation as LLM tool calling. **Pass:** the HTTP request, tool result, empty case, timeout, and Research smoke are recorded with SHA and actual results.

### M4 — Model-selected tools and grounded response

- **MOV-008 — One real tool call.** Use an existing provider boundary if present; any missing shared mechanism needs an explicit dependency change. Validate the model-selected tool name and arguments, return the result with the matching call ID, and obtain a final answer. Bound rounds, tool calls, time, and spend. **Pass:** mocked model tests cover one tool call and a direct final answer.
- **MOV-009 — Three tools and sources.** Register only approved tools; support a bounded sequence of model calls. Answer in the user's language using retrieved facts, up to three explained similar films, and a simple two-film comparison. Build links only from returned movie IDs. **Pass:** deterministic search/details/similar/compare/no-data/ambiguity cases do not invent facts or links.
- **MOV-010 — Failure handling and controlled live slice.** Agree numeric budgets in the OpenSpec design; earlier suggestions of six model rounds, twelve tool calls, and a 60-second total deadline are unapproved defaults. Test invalid arguments, upstream rate limits/timeouts, unsupported tool calling, exhaustion, cancellation, safe errors, and access controls. Run a live model plus TMDB request only with approved dev credentials and budget. **Pass:** mock checks pass and a bounded live request proves actual model-selected tools; if live validation is unavailable, mark the gate `NOT_RUN`, not complete.

### M5 — Trace, usage, and cost

- **MOV-011 — Execution trace.** Record observable request, model, tool, completion, and failure events with order, IDs, timings, and safe summaries; never expose chain-of-thought, secrets, raw sensitive prompts, or untrusted payloads. Trace access must obey auth. **Pass:** events reflect actual calls, errors, and retries in deterministic tests.
- **MOV-012 — Usage metrics.** Record duration, model calls, tool calls, and input/output tokens from actual operations. Define whether retries count as separate attempts. Preserve partial usage on failure and use `null` for unknown values. **Pass:** metrics reconcile with trace and mocked provider usage.
- **MOV-013 — Cost.** Prefer provider-reported cost; otherwise estimate from a recorded model, tariff, currency, date, and known token counts. The candidate formula is `(input_tokens × input_price + output_tokens × output_price) / 1,000,000` when prices are per million tokens. Do not treat unknown usage or price as zero, mix currencies, or claim a full external-service bill from LLM cost alone. **Pass:** deterministic known, zero, unknown, multiple-call, and partial-failure tests; estimates are labeled.

### M6 — Regression and release

- **MOV-014 — Full acceptance.** Run the test matrix below, Ruff, isolated pytest, OpenAPI and Research/health/error regressions, secret checks, and OpenSpec validation. Remove test-only routes and record any `NOT_RUN` checks. **Pass:** the accepted contract and all local release gates have evidence.
- **MOV-015 — Release and remote demonstration.** After explicit release authorization, use the existing CI → verified SHA → GHCR digest → VPS runbook. Verify running digest, readiness, HTTPS smoke, auth, real film data, grounded sources, and trace/metrics where contracted. Record redacted evidence and archive the completed change under the repository workflow. **Pass:** remote T12 succeeds; status becomes Released only after an actual release.

## Test matrix

| ID | Scenario | Expected invariant |
|---|---|---|
| T01 | Greeting | No unnecessary movie tool call. |
| T02 | Film facts | Director and other returned facts have a source. |
| T03 | Similar films | At most three candidates; explanation uses available data. |
| T04 | Compare two films | Both sides use retrieved data and sources. |
| T05 | Unknown title | No invented film; documented no-data response. |
| T06 | Ambiguous title | Clarification or an explained choice. |
| T07 | TMDB 429, 5xx, timeout | Bounded retry and documented safe failure. |
| T08 | Invalid tool arguments | Server validation; no unnecessary network call. |
| T09 | Model lacks tool calling | Explicit, safe provider-capability failure. |
| T10 | Execution limit reached | Termination within budget; documented partial/failure result. |
| T11 | Secrets and access | No secret in response/log/trace; auth enforced. |
| T12 | Remote API | Actual grounded response, verified release identity and health. |
| T13 | Local usage | Counts reconcile with observed operations. |
| T14 | Local cost | Known, zero, unknown, estimate, and partial cases. |
| REG | Existing endpoints | Research, health, error envelope, and OpenAPI remain compatible. |

The T01–T12 numbering is retained from the contributed draft, not verified against the unavailable external CAP specification. CI should use deterministic mocks and the disposable PostgreSQL test environment; live checks are separate. For every gate, record base/tested SHA, environment, redacted command or request, expected and actual result, `PASS`/`FAIL`/`NOT_RUN`, and evidence. A failed gate blocks dependent work; `NOT_RUN` never counts as a pass.

## Definition of done

- [ ] The approved product direction is represented by valid backlog/OpenSpec artifacts with accepted technical scope and contracts.
- [ ] The chosen movie API and existing Research API have passing contract and regression tests.
- [ ] Model-selected calls, three movie tools, grounded answers, errors, limits, and auth are verified.
- [ ] Trace, usage, and cost represent observed or clearly unknown values; T01–T14 and REG have recorded results.
- [ ] The approved release and remote T12 demonstration succeed; the change is archived only after acceptance.

Potential later Movie features, including more filters, sources, saved history, or personalization, require separate planning. English Tutor MVP 0.1 is the next new product; its detailed scope and change IDs remain to be planned. This backlog does not reserve additional CAP IDs.
