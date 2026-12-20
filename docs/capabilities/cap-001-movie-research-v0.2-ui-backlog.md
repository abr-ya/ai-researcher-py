# CAP-001 Movie Research v0.2 — Demo UI Backlog

**Status:** Proposed next CAP-001 Product Track stage. CAP-001 v0.1 API work is in progress; v0.2 has no active OpenSpec change.

## Product sequence

| Stage | Deliverable | Gate to the next stage |
|---|---|---|
| CAP-001 Movie Research v0.1 | Public question-and-answer REST API with grounded movie data, sources and documented limits; Swagger and external clients can use it without a browser demo. | Complete and release the v0.1 API contract and remote acceptance. |
| CAP-001 Movie Research v0.2 | Browser demo module in this repository, static assets on the API VPS, protected gateway and controlled access for invited testers. | Verify the released Q&A contract before client integration; complete the v0.2 acceptance below. |
| English Tutor MVP 0.1 | Next distinct product; scope to be planned separately. | Independent product planning. |

The API service remains usable by Swagger, CLI, Next.js and other clients. The demo is a separate module in this repository: CI builds its static assets, and the existing VPS Nginx serves them. It is not served by FastAPI or bundled into the API runtime image; no separate UI container is planned. The [v0.1 backlog](cap-001-movie-research-v0.1-backlog.md) owns API behavior and tests; this backlog starts after its acceptance.

## API dependency and integration gate

The currently implemented public `POST /api/v1/movie-research` accepts a movie title and optional year and returns title-search candidates. It does not accept a free-form question or return an LLM answer. Its exact request, response and error bodies are in the [published API contract](../api-contract.md); normative behavior is in the [Movie Research API spec](../../openspec/specs/movie-research-api/spec.md). This is implemented behavior, not a claim that the latest release has been verified on the VPS.

The completed `feature-024-movie-llm-tool-execution` is an internal tool-execution slice and does not change the public route. Do not assume Q&A fields such as `answer`, `request_id`, `sources`, `trace`, `usage`, `metrics` or `cost`, or send a `query` body to the current endpoint. Before v0.2 implementation, finalize and archive a dedicated OpenSpec delta for the Q&A request/response, authentication, language and ambiguity behavior, field nullability, errors, limits, retries, cancellation and compatibility with title search.

After the Q&A API is released, compare this backlog's client assumptions with deployed `/openapi.json`; run positive and negative cases locally and over VPS HTTPS; record API version, tested SHA/digest, base URL, date, and redacted requests and actual responses. Publish the verified Q&A request and response examples in the [API contract](../api-contract.md) with the v0.1 change. A second client developer should then be able to integrate without reading Python internals. Until then, the Q&A integration details below are proposed.

For server-to-server clients and the separate Next.js Blog, keep the backend key in server-only configuration, authenticate their users, validate input, enforce their quotas and bounded timeouts, and avoid automatic retries of potentially paid POSTs after ambiguous failures. The Blog is not part of this demo. For the browser demo, the backend key must stay in the same-origin gateway, never in frontend environment variables or the bundle; render model text without raw HTML and display missing facts or unknown usage and cost explicitly.

## Proposed scope

- React, TypeScript and Vite browser module in this repository, with a question form, loading, empty and error states, grounded answer, film cards and sources, and expandable observable trace and usage. Display unknown cost or tokens as unknown, never zero.
- Protected same-origin demo API gateway. It authenticates the tester, validates and forwards only the approved Movie Research Q&A method/path, adds the backend `X-API-Key` server-side, strips incoming identity and API-key headers, validates browser request origin and content type, and keeps the backend port private.
- Individual temporary tester accounts over HTTPS, with credential rotation and revocation. Basic Auth at the existing host Nginx is a candidate subject to a reviewed proxy design and operational test; no credentials enter Git, images or browser bundles.
- Per-account rate limits, a global concurrent-run limit and a global paid-usage budget before tester invitations. Numeric limits and public `429` behavior require an OpenSpec decision; the current API has no quota contract. A proxy-only request limit cannot establish a global spending cap.
- Build the UI independently from the Python image in CI and deliver versioned static assets to the same VPS. Nginx serves the assets; the API keeps its own image and environment settings. A UI-only change must not rebuild or redeploy the API image.

## Delivery requirements

- **Independent build:** the React module has its own locked build and artifact. A UI-only change does not rebuild or redeploy the Python image; a backend release can retain the current UI version.
- **Versioned static assets:** every UI artifact records its source Git SHA. Stage releases in separate versioned directories, then switch the active version atomically; retain the previous version for rollback. Record the deployed UI SHA alongside the compatible API image digest, which may come from an earlier commit.
- **Security:** Nginx protects both the UI and same-origin gateway for invited testers. The gateway adds the backend `X-API-Key` on the server; the key never appears in static assets, browser traffic, frontend configuration or logs. Test direct-access and header-injection bypasses.

**Out of scope:** changes to the v0.1 API body without a spec delta, registration or full user accounts, saved movie history, a new database solely for the demo, Blog authentication and Blog integration.

## Decisions before promotion

1. Finish and release CAP-001 v0.1 Q&A and complete the API integration gate above.
2. Specify how the existing Nginx serves versioned UI assets and routes requests to the protected gateway on the shared VPS; update the [deployment runbook](../ci-cd/deployment.md). Review credential storage, header stripping, Origin/CSRF checks, coordinated rollback and bypass tests.
3. Specify quota ownership and atomic enforcement, a defensible paid-usage ceiling, and safe `429` behavior.
4. Split client, gateway/security and rollout into change-sized OpenSpec proposals. Promote one at a time after the active v0.1 change archives, using the next unused repository `feature-` or `ops-` ID. `DMO-xxx` labels below are planning tasks, not OpenSpec IDs.

## Proposed backlog

| ID | Outcome | Acceptance |
|---|---|---|
| DMO-001 | Finalize client integration contract | Deployed OpenAPI, API contract and redacted HTTPS examples agree on Q&A fields, auth and errors. |
| DMO-002 | Build browser module in this repository | Locked build, offline component tests and local page cover question, loading, empty and error states. |
| DMO-003 | Render grounded result | Answer, film cards and source links use contracted fields; missing facts and unknown usage/cost remain explicit. |
| DMO-004 | Protect UI and gateway; add tester accounts | Nginx guards both surfaces; two accounts succeed; wrong/revoked credentials, direct-backend bypass, header injection and cross-origin POSTs fail; no key appears in the bundle or browser traffic. |
| DMO-005 | Enforce demo limits | Per-account rate, global concurrency and paid budget gates are tested under concurrent requests; documented safe `429` responses match the spec. |
| DMO-006 | Add independent UI build and versioned release | UI-only changes do not rebuild or redeploy the Python image; each static release records its Git SHA, switches atomically, passes smoke checks and rolls back to the prior version. The release record pairs the UI SHA with the deployed API digest. |
| DMO-007 | Run invited-tester acceptance | HTTPS Q&A smoke, auth failure cases, grounded sources, trace/usage presentation and rollback evidence are recorded with release SHA. |
DMO-008 | Review answer quality against the execution budgets | Collected tester feedback on answer quality is reviewed against the v0.1 execution budgets (4 generations / 3 tool calls / 45 s per request, set in `feature-025`); if answers are too thin, raising the generation and tool-call budgets is the first lever to evaluate, as a spec delta — this evaluation is only possible once the demo UI delivers real usage. |

## Release and operations

Add an independent UI artifact and deployment path to the existing verified release flow on the same VPS. Nginx serves the active versioned static directory and protects the UI and gateway; the API image and its secret settings remain separate. Record the UI Git SHA and deployed API image digest for each release. Document atomic UI activation and rollback, plus coordinated rollback when a release changes both UI and API. Live paid smoke and tester invitations require an explicit budget and owner authorization. No estimate is committed until gateway, hosting and budget-control designs are reviewed.
