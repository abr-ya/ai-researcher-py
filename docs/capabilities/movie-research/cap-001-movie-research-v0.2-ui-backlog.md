# CAP-001 Movie Research v0.2 — Demo UI Backlog

**Status:** Proposed next CAP-001 Product Track stage. The title-search and Q&A API routes are live and verified; v0.1 M5–M6 remain. Local React development may begin now, while hosted UI release and invited-tester access remain gated. No v0.2 implementation change is active.

## Product sequence

| Stage | Deliverable | Gate to the next stage |
|---|---|---|
| CAP-001 Movie Research v0.1 | Public question-and-answer REST API with grounded movie data, sources and documented limits; the current `answer`, `sources`, `trace`, and `usage` contract is live. | Complete M5–M6 and final v0.1 acceptance before the hosted UI release. |
| CAP-001 Movie Research v0.2 | Browser demo module in this repository, static assets on the API VPS, protected gateway and controlled access for invited testers. | Local client development may start against the verified Q&A contract; complete gateway/security and v0.2 acceptance before hosting or inviting testers. |
| Math Tutor v0.1 | Proposed fast closed demo using the local React foundation; its own engine, API and acceptance. | Protected gateway, quotas and independent UI release before hosting. |
| English Tutor MVP 0.1 | Later distinct product; scope to be planned separately. | Independent product planning. |

The API service remains usable by Swagger, CLI, Next.js and other clients. The demo is a separate module in this repository: CI will build its static assets, and the existing VPS Nginx is the proposed host. It is not served by FastAPI or bundled into the API runtime image; no separate UI container is planned. The [v0.1 backlog](cap-001-movie-research-v0.1-backlog.md) owns API behavior and tests. Local client development can run in parallel with v0.1 M5–M6; the hosted demo still follows final v0.1 acceptance.

## API dependency and integration gate

The public `POST /api/v1/movie-research` accepts a title and optional year and returns title-search candidates. The separate `POST /api/v1/movie-research/query` accepts a free-form `query` and currently returns `answer`, `sources`, `trace`, and `usage`. Both routes passed production HTTPS checks on 2026-12-21 in [`ops-016-production-provider-activation`](../../../openspec/changes/archive/2026-12-21-ops-016-production-provider-activation/tasks.md). Their exact request, response and error bodies are in the [published API contract](../../api-contract.md); normative behavior is in the [Movie Research API spec](../../../openspec/specs/movie-research-api/spec.md).

The completed `feature-025-movie-research-qa-api` published the Q&A route and its bounded execution contract; `feature-026-movie-trace-usage` added the current `trace` and `usage` fields. Client code may rely on `answer`, `sources`, `trace`, and `usage`. A top-level `request_id`, `metrics`, and `cost` are not in today's Q&A response. Do not send a `query` body to the title-search endpoint.

Before binding the local client to the live API, compare its assumptions with deployed `/openapi.json` and the [published examples](../../api-contract.md); record the tested SHA/digest, base URL, date, and redacted positive and negative responses. The production title-search and Q&A smoke is already recorded in `ops-016`; client integration still needs its own contract check. Mock-driven local UI development can begin immediately against the released `answer`, `sources`, `trace`, and `usage` fields. The UI can first render answer and sources, then add a view for the released observations.

For server-to-server clients and the separate Next.js Blog, keep the backend key in server-only configuration, authenticate their users, validate input, enforce their quotas and bounded timeouts, and avoid automatic retries of potentially paid POSTs after ambiguous failures. The Blog is not part of this demo. For the browser demo, the backend key must stay in the same-origin gateway, never in frontend environment variables or the bundle; render model text without raw HTML and display missing facts or unknown usage and cost explicitly.

## Local development and API key boundary

Start the React/TypeScript/Vite module with deterministic mocked API responses, then integrate the current Q&A contract through a **loopback-only development server/proxy** if real calls are needed. The browser sends a same-origin request without `X-API-Key`; the development proxy adds a development backend key from a local, git-ignored server-side environment file and forwards only explicitly allowlisted Movie Research method/path combinations to a local or development API. Use an approved budget for any paid live call. Do not expose that proxy to a LAN or the public internet. The production same-origin gateway is a separate reviewed implementation, not a Vite dev-server configuration copied into production.

Never put the backend key in `VITE_*`, `import.meta.env`, React source, static config, a build argument that is embedded into assets, or a request sent by the browser. Before any hosted release, inspect the built assets and browser Network traffic for the key, and test that the gateway strips a browser-supplied `X-API-Key` before injecting its own. The UI can render `answer`, `sources`, `trace`, and `usage` now; cost is absent until a later contract releases it.

### First implementation slice: local client only

Promote DMO-001–004 as one client-sized OpenSpec change when this work is selected. It may be developed while v0.1 M5–M6 remain open, subject to the repository's one-active-change rule. Its deliverable is a reproducible local browser module and a development-only integration path, not a hosted demo. Keep the browser's API URL relative so the same client can later sit behind a reviewed same-origin gateway; the exact public gateway route is decided in that later change.

1. Freeze fixtures from the current `POST /api/v1/movie-research/query` contract: a valid `{"query": ...}` request, `answer` with ordered `sources`, an empty-source answer, validation failure and safe service failure. Check deployed OpenAPI before a real integration call. Include the released trace and usage fields in fixtures; do not treat cost as an existing response field.
2. Create the React/TypeScript/Vite module with a locked dependency tree and local scripts for development, test and build. Implement a question form, pending state, answer, sources, empty-source state and safe error display against deterministic fixtures. Render model text as text rather than raw HTML; derive film links only from returned positive movie IDs.
3. Add a loopback-only, server-side development proxy for the approved Q&A method and path. The browser sends no backend credential; the proxy rejects other paths and methods, strips any browser-supplied `X-API-Key`, and injects a development key from a git-ignored server-side environment file. Bound the forwarded request and use an approved budget for paid calls. The production gateway must be designed separately.
4. Verify the local page, component states, production build and one controlled integration call. Inspect generated assets and browser Network traffic for credentials; record the tested API SHA/digest, URL, date and redacted responses. Mock-only checks validate the UI states but do not complete DMO-004.

## Proposed scope

- React, TypeScript and Vite browser module in this repository, with a question form, loading, empty and error states, grounded answer, film cards and sources. Add an expandable view of the released observable trace and usage. Display unknown cost or tokens as unknown, never zero.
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

1. For the local client change, use the released `answer`/`sources`/`trace`/`usage` Q&A contract and complete its integration check above. Finish M5–M6 and v0.1 final acceptance before the hosted demo release or invited-tester access.
2. Specify how the existing Nginx serves versioned UI assets and routes requests to the protected gateway on the shared VPS; update the [deployment runbook](../../ci-cd/deployment.md). Review credential storage, header stripping, Origin/CSRF checks, coordinated rollback and bypass tests.
3. Specify quota ownership and atomic enforcement, a defensible paid-usage ceiling, and safe `429` behavior.
4. Split local client (DMO-001–004), gateway/security (DMO-005–006) and rollout (DMO-007–009) into change-sized OpenSpec proposals. The local client may be promoted while M5–M6 proceed, under the one-active-change rule; gateway and rollout proposals retain the release gates above. Use the next unused repository `feature-` or `ops-` ID. `DMO-xxx` labels below are planning tasks, not OpenSpec IDs.

## Proposed backlog

| ID | Outcome | Acceptance |
|---|---|---|
| DMO-001 | Freeze the current client contract and fixtures | Deployed OpenAPI and the API contract agree on `query`, `answer`, ordered `sources`, validation and safe errors; fixtures cover success, empty sources and failures with released trace/usage fields and without assuming cost. |
| DMO-002 | Build the local browser module | React/TypeScript/Vite module has a locked build, offline component tests and local page covering question, pending, answer, empty-source and error states; no backend key enters source or assets. |
| DMO-003 | Render the grounded result | Answer is rendered as text; film cards and source links use only returned IDs and fields; missing release dates and unknown usage/cost are explicit. |
| DMO-004 | Integrate through a development-only proxy | Loopback-only proxy allowlists the Q&A request, adds the development key server-side, strips browser-supplied API-key headers and rejects other routes; controlled integration evidence and bundle/Network credential checks pass. |
| DMO-005 | Protect hosted UI and gateway; add tester accounts | Nginx guards both surfaces; two accounts succeed; wrong/revoked credentials, direct-backend bypass, header injection and cross-origin POSTs fail; no key appears in the bundle or browser traffic. |
| DMO-006 | Enforce hosted demo limits | Per-account rate, global concurrency and paid budget gates are tested under concurrent requests; documented safe `429` responses match the spec. |
| DMO-007 | Add independent UI build and versioned release | UI-only changes do not rebuild or redeploy the Python image; each static release records its Git SHA, switches atomically, passes smoke checks and rolls back to the prior version. The release record pairs the UI SHA with the deployed API digest. |
| DMO-008 | Run invited-tester acceptance | HTTPS Q&A smoke, auth failure cases, grounded sources, trace/usage presentation and rollback evidence are recorded with release SHA. |
| DMO-009 | Review answer quality against the execution budgets | Collected tester feedback on answer quality is reviewed against the v0.1 execution budgets (4 generations / 3 tool calls / 45 s per request, set in `feature-025`); if answers are too thin, raising the generation and tool-call budgets is the first lever to evaluate, as a spec delta — this evaluation is only possible once the demo UI delivers real usage. |

## Release and operations

Add an independent UI artifact and deployment path to the existing verified release flow on the same VPS. Nginx serves the active versioned static directory and protects the UI and gateway; the API image and its secret settings remain separate. Record the UI Git SHA and deployed API image digest for each release. Document atomic UI activation and rollback, plus coordinated rollback when a release changes both UI and API. Live paid smoke and tester invitations require an explicit budget and owner authorization. No estimate is committed until gateway, hosting and budget-control designs are reviewed.
