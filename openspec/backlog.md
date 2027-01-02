# OpenSpec Backlog

Planning index for work that has not become an OpenSpec change yet.

This file is **not** an OpenSpec artifact and is not read by the `openspec` CLI.
It answers "what is next?", while the OpenSpec folders answer "what is true now?"
and "what are we building right now?".

## Sources of truth

| Question | Source |
|---|---|
| How does the system behave today? | `openspec/specs/` |
| What changes are in flight? | `openspec/changes/` (also `openspec list`) |
| What was already built? | `openspec/changes/archive/` |
| What is the product and where is it going? | `docs/ROADMAP.md` |
| What must the current stage deliver? | `docs/MVP_0.1.md` |
| How do I use the API once it exists? | `README.md` |
| How should agents and developers work? | `AGENTS.md` |
| How is one change driven end to end? | `docs/openspec-workflow.md` |
| What is queued but not started? | this file |
| What is planned for the next stage (MVP 0.2)? | `docs/MVP_0.2_BACKLOG.md` |

If this file disagrees with `openspec list` or the specs, the OpenSpec data wins and
the backlog row must be corrected.

## Statuses

| Status | Meaning |
|---|---|
| `Proposed` | Candidate item. No active change exists yet. |
| `In Progress` | An active change directory exists for this item. |
| `Done` | The change was archived and the specs now describe the result. |
| `Dropped` | Will not be built; keep the row with a one-line reason. |

Rules:

- A row becomes `In Progress` only when `openspec/changes/<id>/` exists — not when
  the item is merely discussed.
- Exactly one active change per row. If an item needs several changes, split it
  before promotion.
- For a solo project, keep **at most one `In Progress` item at a time**.
- Mark `Done` only after the change is archived. If the archive happened but the
  row was not updated, fix the row immediately.

## IDs and naming

Prefixes:

- `feature-NNN-kebab-name` — new user-visible behavior
- `bug-NNN-kebab-name` — incorrect behavior against a published requirement
- `debt-NNN-kebab-name` — known quality, security or reliability gap without a published requirement yet
- `refactor-NNN-kebab-name` — internal change that preserves behavior
- `research-NNN-kebab-name` — investigation or spike; may produce no code
- `ops-NNN-kebab-name` — deployment, infrastructure, tooling

Rules:

- `NNN` is a zero-padded three-digit number, counted **per prefix**, starting at `001`.
- Take the lowest unused number; never reuse or renumber IDs.
- The same name is used for the OpenSpec change directory, the git branch, and the
  PR/proposal title: `feature-001-short-name`.
- Rename an item only before it is promoted.
- Keep scope to one change-sized outcome. If it cannot ship as one change, split it
  while it is still in the backlog.

## Features

MVP 0.1 is decomposed into `feature-001` through `feature-009`. MVP 0.2 changes enter
this table one at a time as they are promoted. Each row is one change-sized outcome,
one OpenSpec change and one branch.

| ID | Status | Scope | Design reference |
|---|---|---|---|
| `feature-001-project-scaffold` | Done | Initialize the uv-managed Python project: `pyproject.toml`, `uv.lock`, Ruff config, `.gitignore`, `.env.example`, and the `app/` package layout from `docs/MVP_0.1.md` §5 | `openspec/changes/archive/2026-12-09-feature-001-project-scaffold/`, `docs/MVP_0.1.md` §3, §5, §9 |
| `feature-002-app-foundation` | Done | FastAPI app factory, pydantic-settings configuration, `/health` and `/health/ready` endpoints with the liveness/readiness split | `openspec/changes/archive/2026-12-10-feature-002-app-foundation/`, `docs/MVP_0.1.md` §4, §7.1, §9 |
| `feature-003-database-layer` | Done | SQLAlchemy 2.x models (Research), synchronous session dependency and Alembic migration setup on top of the engine created in `feature-002` | `openspec/changes/archive/2026-12-10-feature-003-database-layer/`, `docs/MVP_0.1.md` §4, §6, §10 |
| `feature-004-research-crud-api` | Done | Research schemas, repository, service and the CRUD endpoints under `/api/v1`, including the list envelope and sorting | `openspec/changes/archive/2026-12-10-feature-004-research-crud-api/`, `docs/MVP_0.1.md` §5, §6, §7.2–7.5 |
| `feature-005-api-key-authorization` | Done | `X-API-Key` dependency, `401` on missing or wrong key, health endpoints left unprotected | `openspec/changes/archive/2026-12-11-feature-005-api-key-authorization/`, `docs/MVP_0.1.md` §8 |
| `feature-006-error-contract` | Done | Structured error response body and status-code mapping, with no stack trace or secret in any error | `docs/MVP_0.1.md` §7.6 |
| `feature-007-cross-cutting-test-suite` | Done | Test suite covering the full matrix — health, Research CRUD, validation and security — against an isolated test database | `openspec/changes/archive/2026-12-12-feature-007-cross-cutting-test-suite/`, `docs/MVP_0.1.md` §11 |
| `feature-008-docker-image` | Done | Reproducible `docker/Dockerfile` built from the lockfile, non-root user, clean shutdown, plus `docker-compose.yml` | `openspec/changes/archive/2026-12-12-feature-008-docker-image/`, `docs/MVP_0.1.md` §12 |
| `feature-009-ci-github-actions` | Done | GitHub Actions workflow: install Python, install uv, sync from the lockfile, run Ruff and pytest | `openspec/changes/archive/2026-12-12-feature-009-ci-github-actions/`, `docs/MVP_0.1.md` §14 |
| `feature-010-llm-provider-contract` | Done | Define a synchronous provider-neutral generation contract, safe result and failure types, and a deterministic offline fake; no public AI endpoint or real adapter | `openspec/changes/archive/2026-12-20-feature-010-llm-provider-contract/`, `docs/MVP_0.2_BACKLOG.md` §0.2.2 |
| `feature-011-first-adapter` | Done | Add the first production LLM adapter using the selected gateway and OpenAI SDK, with safe configuration and offline tests | `openspec/changes/archive/2026-12-20-feature-011-first-adapter/`, `docs/MVP_0.2_BACKLOG.md` §0.2.2 |
| `feature-021-llm-tool-calling` | Done | Extend the provider-neutral LLM contract, real adapter and offline fake for model-selected tool calls and correlated continuation; no Movie execution or public route | `openspec/changes/archive/2026-12-20-feature-021-llm-tool-calling/`, `docs/adr/0002-movie-research-integration.md` |
| `feature-022-movie-data-tools` | Done | Add bounded TMDB-backed search, details, and similar-film operations with safe configuration and offline tests; no public Movie route or LLM orchestration | `openspec/changes/archive/2026-12-20-feature-022-movie-data-tools/`, `docs/capabilities/movie-research/cap-001-movie-research-v0.1-backlog.md` |
| `feature-023-movie-research-search-api` | Done | Expose authorized movie title/year search at the public Movie Research route with safe errors and normalized candidates | `openspec/changes/archive/2026-12-20-feature-023-movie-research-search-api/` |
| `feature-024-movie-llm-tool-execution` | Done | Add bounded server-controlled execution of one model-selected movie search and correlated final generation | `openspec/changes/archive/2026-12-20-feature-024-movie-llm-tool-execution/` |
| `feature-025-movie-research-qa-api` | Done | Public movie Q&A route with model-selected tools over a bounded multi-round loop, grounded answers with sources, and agreed budgets (CAP-001 v0.1 M4, MOV-009 + MOV-010) | `openspec/changes/archive/2026-12-20-feature-025-movie-research-qa-api/` |
| `feature-026-movie-trace-usage` | Done | Added a sanitized execution `trace` and observed `usage` to successful movie Q&A responses, kept safe partial diagnostics on failure with the error envelope unchanged, and deferred the local full-suite run to `manual-011` until Docker lands (`ops-014`) (CAP-001 v0.1 M5, MOV-011 + MOV-012; cost MOV-013 follows) | `openspec/changes/archive/2026-12-21-feature-026-movie-trace-usage/`, `docs/manual-testing-backlog.md` |
| `feature-027-movie-demo-local-client` | Proposed | CAP-001 v0.2 local React/TypeScript/Vite client (DMO-001–004): current Q&A contract fixtures, question/answer/sources UI, and a loopback-only development proxy that keeps the API key server-side. Reuse the shared React shell if the Math Tutor technical sprint builds it first. No VPS hosting, tester access or production gateway in this change. Promote only when selected under the one-active-change rule; `feature-026` is complete and the remaining backend candidates are the M5 cost change (MOV-013) and M6 acceptance. | `docs/capabilities/movie-research/cap-001-movie-research-v0.2-ui-backlog.md` §First implementation slice |

### Math Tutor technical UI sprint — proposed first

The [technical UI sprint](../docs/capabilities/math-tutor/technical-ui-sprint.md) validates
the deployed tester-to-model-to-database path before Math Tutor product work. These
proposed changes do not become active until their OpenSpec directories exist. Promote
only one at a time; the final hosted acceptance follows the gateway and model slice.

| ID | Status | Scope | Design reference |
|---|---|---|---|
| `feature-034-math-demo-react-shell` | Done | Separately built React/TypeScript shell and Math Tutor placeholder page with offline checks (TUI-001). Reuse `feature-027` if already available, without requiring Movie UI work. | `docs/capabilities/math-tutor/technical-ui-sprint.md` |
| `feature-035-math-demo-access-hosting` | Done | Individual temporary tester access, protected same-origin gateway, versioned HTTPS static hosting and bypass checks (TUI-002–003). | `docs/capabilities/math-tutor/technical-ui-sprint.md` |
| `feature-036-math-demo-model-record` | Done | Feature-gated fixed model smoke, server-verified tester attribution, Alembic interaction records and usage display, verified offline (TUI-004–005); hosted activation and TUI-006 core acceptance completed in archived `ops-023` (deferred rollback/log QA tracked as `ops-025`). | `openspec/changes/archive/2026-12-26-feature-036-math-demo-model-record/` |

### Math Tutor v0.1 — product changes

The owner prioritizes a closed Math Tutor MVP after the technical UI sprint. These
rows are separate change-sized outcomes, not an active change or a new platform version.
The [product backlog](../docs/capabilities/math-tutor/backlog.md) supplies MATH task
labels and acceptance; the [development todo](../docs/capabilities/math-tutor/mvp-0.1-todo.md)
tracks progress. Each active change keeps its implementation steps in `tasks.md`. Promote one row at a time; the original temporary draft
was removed after its product-level content was integrated here and in the product docs.

| ID | Status | Scope | Design reference |
|---|---|---|---|
| `feature-028-math-tutor-engine` | Done | Preflight, bounded AST parser with trusted exact SymPy arithmetic, seeded exercise generator, deterministic step equivalence/completion and offline tests (MATH-001–003). No public route. | `openspec/changes/archive/2026-12-27-feature-028-math-tutor-engine/` |
| `feature-029-math-tutor-session-api` | Done | Bounded, feature-gated direct REST sessions with exact step checks, two deterministic hints and an honest fixed question fallback (MATH-004–005); verified through offline TestClient and engine checks. No model or browser. | `openspec/changes/archive/2026-12-27-feature-029-math-tutor-session-api/` |
| `feature-030-math-tutor-question-intents` | Done | After the browser pilot, replace the fixed question fallback with three typed Math tool handlers, bounded model-selected `analyze_equation`, safe intents, provider/fake checks, quotas and privacy-safe observations (Math Tutor v0.1, MATH-006 + MATH-007; offline evidence MT09–11, MT14, MT17–18 and a small happy-path check; the budgeted live `analyze_equation` smoke and manual QA are tracked in `feature-037`; gateway QA completed in archived `ops-026`; hosted acceptance and full MT01–20 evidence stay `feature-033`; controlled release, rollback and closure stay `feature-038`). | `openspec/changes/archive/2026-12-28-feature-030-math-tutor-question-intents/` |
| `feature-031-math-tutor-demo-client` | Done | Protected React exercise flow, step and hint feedback, labelled fixed question fallback, recovery, offline client checks and first local browser pilot (MATH-008 client part). No free-form model answers. | `openspec/changes/archive/2026-12-28-feature-031-math-tutor-demo-client/`, `docs/capabilities/math-tutor/backlog.md` §Delivery order and gates |
| `feature-032-math-tutor-demo-gateway` | Done | Protected Math session adapters through the existing demo gateway, with tester ownership, independent token, per-tester quota and focused Origin/access checks. Local API gate passed; expanded QA completed in archived `ops-026` before hosted release. No browser or model. | `openspec/changes/archive/2026-12-27-feature-032-math-tutor-demo-gateway/`, `docs/capabilities/math-tutor/backlog.md` §Delivery order and gates |
| `feature-033-math-tutor-acceptance` | Done | _Archived 2026-12-29._ Recorded the MT01–20 acceptance ledger with redacted evidence (MT01–19 PASS; MT20 `NOT_RUN`, explicitly transferred to `ops-022`), ran integration/regression and authorized closed HTTPS/live/degraded checks, and documented integration guidance and v0.1 limitations (MATH-009). Release prerequisites stay separate. | `openspec/changes/archive/2026-12-29-feature-033-math-tutor-acceptance/` |
| `feature-038-math-tutor-demo-release` | Done | MATH-010: accepted the already-served production API/demo pair after compatible release preflight, hosted learner acceptance, same-day HTTPS smoke and rollback evidence; closed Math Tutor v0.1. The locally verified React control-order change follows normal frontend delivery after merge and was not claimed as hosted. Prerequisites `feature-033`, `ops-022`/MT20, `ops-025`, and `ops-026` are complete. No new API behavior, schema, provider call, or further v0.2 UX work is in scope. | `openspec/changes/archive/2027-01-02-feature-038-math-tutor-demo-release/`, `docs/capabilities/math-tutor/mvp-0.1.md` §Acceptance matrix |
| `feature-037-math-tutor-question-qa` | Done | Passed the budgeted development-key model-selected `analyze_equation` and degraded checks with redacted evidence after correcting the output-token and final JSON-format incompatibilities (manual-013). | `docs/manual-testing-backlog.md` §manual-013, `openspec/changes/archive/2026-12-29-feature-037-math-tutor-question-qa/` |

`feature-029`, `feature-030`, `feature-032`, `feature-031`, `feature-037`, `feature-033`, `ops-022`, `ops-025`, and `ops-026` are complete. Math Tutor v0.1 is complete; `feature-038` controlled hosted release and closure (`MATH-010`) is archived. The first local/dev browser pilot passed in `feature-031`, the budgeted live question smoke passed in `feature-037`, and MT20 rollback/restore evidence passed in `ops-022`.

### Math Tutor v0.2 learner UX — proposed; frontend work independent of v0.1 release checks

The [v0.2 learner UX backlog](../docs/capabilities/math-tutor/mvp-0.2-learner-ux-backlog.md)
owns UX-001–009 and UX-T01–12. UX-001–007 can proceed while v0.1 DevOps checks
remain pending, once the scope is agreed and the active-change slot is free.
MT20 evidence and v0.1 closure gate the v0.2 hosted release (UX-008), not
frontend development. Identity, durable learning progress and
curriculum expansion are separate future decisions.

| ID | Status | Scope | Design reference |
|---|---|---|---|
| `feature-039-math-tutor-learner-ux` | Done | Protected React learner home, exercise workspace and in-session timeline, contextual help, completion/recovery and responsive accessibility are implemented locally with offline component/build/asset/viewport checks passing. UX-007 local acceptance is complete under the owner-approved revised method: local Vite frontend against the hosted VPS demo gateway with two active testers, wrong/accepted steps, two hints, solved/next exercise, restart cancellation, sign-out and account switch (no Ask Tutor/model call, no VPS file/config/database change, redacted evidence; 75 client tests, build, offline Python regressions). Hosted acceptance and controlled demo release (UX-008–009) remain a separate proposed gate after v0.1 closure; `ops-022`/MT20 and `ops-025` gates are complete. Reuse the current Math API and tester gateway; no new identity or durable progress. | `docs/capabilities/math-tutor/mvp-0.2-learner-ux-backlog.md`, `openspec/changes/archive/2026-12-31-feature-039-math-tutor-learner-ux/` |
| `feature-040-math-tutor-question-context` | Done | _Archived 2027-01-02._ Make free-question answers relevant to the learner's current equation while preserving v0.1 safety. `analyze_equation` reports the safe category plus boolean structural flags (fractions, parentheses, variable on both sides, negative); the provider prompt carries that bounded profile; reviewed operation-choice intents/templates `multiply_both_sides`, `divide_both_sides`, `move_term` map to Russian guidance without exposing roots, coefficients, numbers, equation text, evaluated next equalities or raw model output; answer-request refusal, prompt-injection resistance, request/deadline/rate bounds and privacy-safe logs are preserved. Offline/fake-provider/API/demo-gateway tests and docs passed; the separate minimal manual live-smoke/real-UI QA slice remains proposed as `ops-029-math-tutor-question-context-qa`. | `openspec/changes/archive/2027-01-02-feature-040-math-tutor-question-context/`, `app/services/math_tutor_questions.py`, `app/services/math_tutor_tools.py`, `docs/capabilities/math-tutor/api-contract.md`, `docs/capabilities/math-tutor/mvp-0.1.md` |

Row template:

```md
| `feature-001-short-name` | Proposed | One change-sized outcome | `docs/MVP_0.1.md` §N or `AGENTS.md` section |
```

## Bugs

| ID | Status | Scope | Design reference |
|---|---|---|---|

Row template:

```md
| `bug-001-short-name` | Proposed | Observed wrong behavior and expected behavior | `AGENTS.md` section or issue link |
```

## Refactoring

| ID | Status | Scope | Design reference |
|---|---|---|---|
| _(empty — add refactoring rows as they are planned)_ | | | |

Row template:

```md
| `refactor-001-short-name` | Proposed | Internal change with no intended behavior change | `AGENTS.md` section or issue link |
```

A refactor must preserve the current API contracts. If it changes behavior, it is a
`feature`, `bug` or `debt` instead.

## Tech debt

| ID | Status | Scope | Details |
|---|---|---|---|
| `debt-001-bounded-database-calls` | Done | Every database call of a request is unbounded: with no `statement_timeout` and no transaction bound, a database that stalls at the pooler leaves the request hanging instead of answering `503` or `500` (observed on 2026-12-11: `GET /api/v1/research` unanswered after 20 s while the database was degraded) | `openspec/changes/archive/2026-12-15-debt-001-bounded-database-calls/`, `docs/api-contract.md` |
| `debt-002-reuse-probe-engine` | Done | The readiness probe builds a fresh engine on every call, paying the dialect initialisation on each check (2.3-2.9 s against 1.3 s for a raw connection) and leaving an abandoned worker thread behind when the deadline passes | `openspec/specs/service-health/spec.md`, archived `feature-002-app-foundation` design |
| `debt-003-shared-host-ssh-hardening` | Proposed | _medium priority._ The production host is shared with other projects and is reached from several machines. Observed baseline: `PermitRootLogin yes`, `PasswordAuthentication yes`, no `AllowUsers`, `ufw` not installed, and another project listens publicly on `*:8800`. Decide a host-wide policy (key-first login, per-account allow-list, `fail2ban`, a firewall that keeps the ports of every project on the machine reachable) and apply it without cutting the other projects off. Re-checked 2026-12-15 during `ops-003`: key login still works, `ss -tlnp` shows only this project's expected listeners (Nginx on 80/443, the container on `127.0.0.1:8000`), 443 is open and 8000 closed from the outside, and the sshd values above are unchanged — the item stays open | `docs/ci-cd/deployment.md` §1 and §4, `docs/MVP_0.1.md` §13 |
| `debt-004-cap001-planning-sync` | Done | Correct stale CAP-001 roadmap/backlog status, make M5 the next backend priority, and allow local React work in parallel while preserving the UI release and API-key gates | `openspec/changes/archive/2026-12-21-debt-004-cap001-planning-sync/` |

Row template:

```md
| `debt-001-short-name` | Proposed | One quality/security gap | `AGENTS.md` section or issue link |
```

## Research and spikes

| ID | Status | Scope | Design reference |
|---|---|---|---|
| `research-001-search-provider-evaluation` | Proposed | Compare search providers and recommend one for the MVP 0.3 Research Engine stage; no code | `docs/capabilities/researcher/roadmap.md` §MVP 0.3 |
| `research-002-llm-provider-evaluation` | Done | Qualified the chosen MVP 0.2 path — polza.ai gateway via the OpenAI SDK, primary model `deepseek/deepseek-v4.1-flash-1214` — with isolated scripts under `experiments/llm` (never a production dependency): system/user messages, JSON mode, usage extraction, timeouts, error behavior, Russian/English; deliverable: `docs/research/llm-provider-evaluation.md` and the provider/SDK/model ADR; httpx-direct, LiteLLM and Ollama recorded as considered and deferred | `openspec/changes/archive/2026-12-14-research-002-llm-provider-evaluation/`, `docs/adr/0001-llm-provider-polza-openai-sdk.md` |
| `research-004-movie-research-architecture-audit` | Done | Audit CAP-001 integration against the current service and decide the movie route, shared dependencies, and H2 handoff without changing runtime behavior | `openspec/changes/archive/2026-12-20-research-004-movie-research-architecture-audit/`, `docs/architecture/audit.md`, `docs/adr/0002-movie-research-integration.md` |

Row template:

```md
| `research-001-short-name` | Proposed | Question to answer and expected deliverable | Relevant spec, README or issue |
```

`Done` for `research-` means the investigation is finished and its findings are
recorded (in a spec, ADR, issue, or follow-up change) — not that code was shipped.

## Operations

| ID | Status | Scope | Design reference |
|---|---|---|---|
| `ops-001-vps-deployment` | Done | Prepared the VPS and the deployment artifacts: `deploy` user, 2 GB swap, Docker with capped logs, the tracked Nginx site, the runbook and the certificate procedure; nothing is public yet | `openspec/changes/archive/2026-12-13-ops-001-vps-deployment/`, `docs/ci-cd/deployment.md`, `docs/ci-cd/https-without-domain.md` |
| `ops-002-vps-deployment-run` | Done | Ran the prepared deployment: clone, secrets, TLS certificate, first start, production key and the end-to-end verification that closed MVP 0.1 acceptance items 12–14 (§16) | `openspec/changes/archive/2026-12-13-ops-002-vps-deployment-run/`, `docs/ci-cd/deployment.md`, `docs/MVP_0.1.md` §12, §13 |
| `ops-003-environment-separation` | Done | Separated the development and production databases: a `dev` branch in the same Neon project with a reset password, dev-first migrations, runbook and AGENTS notes; re-checked the deployment's firewall/SSH posture and recorded it on `debt-003` without closing it | `openspec/changes/archive/2026-12-15-ops-003-environment-separation/`, `docs/ci-cd/deployment.md` §9, `docs/MVP_0.2_BACKLOG.md` §0.2.1 |
| `ops-004-ai-deployment-config` | Done | Pass existing TMDB and LLM settings securely to production and emergency containers; align Movie Q&A proxy/shutdown deadlines and verify VPS activation | `openspec/changes/archive/2026-12-21-ops-004-ai-deployment-config/`, `docs/MVP_0.2_BACKLOG.md` §0.2.5; post-merge live activation is next task `ops-016-production-provider-activation` (`manual-010-live-production-activation`) |
| `ops-006-custom-domain-https` | Proposed | _Optional, no stage depends on it._ Buy a domain, point DNS at the VPS, issue the Let's Encrypt certificate for the new name and update `server_name` and the certificate paths; clients switch the base URL. The HTTPS procedure itself is already documented and does not change | `docs/ci-cd/https-without-domain.md`, `docs/ci-cd/deployment.md` §12 |
| `ops-007-release-preparation` | Done | First change of the auto-deploy plan: audit the release infrastructure (repository and VPS), record the owner-ratified release design (public GHCR, short downtime, forced-command SSH, SHA/digest identity, expand/contract migrations, conditional rollback, atomic release state), and make the CI/CD boundary normative — the `continuous-integration` spec, `tests/test_ci_workflow.py` and `AGENTS.md` distinguish the check pipeline from a future deployment workflow gated on a verified `master` commit | `openspec/changes/archive/2026-12-16-ops-007-release-preparation/`, `docs/ci-cd/auto-deploy-roadmap.md`, `docs/ci-cd/auto-deploy-backlog.md` |
| `ops-008-container-publishing` | Done | Added an audited workflow that publishes a verified `master` SHA to GHCR by digest and reports GitHub build and publication timings; the first live run is the entry gate of `ops-009` | `openspec/changes/archive/2026-12-16-ops-008-container-publishing/`, `openspec/specs/container-publishing/spec.md` |
| `ops-009-image-deployment` | Done | Audit the first GHCR image and pull it read-only on the VPS; implement the manual digest release path and pass a short disposable core gate for migration failure, smoke, rollback and retention before merge; the extended matrix follows in `ops-013`, and the first live release in `ops-010` | `openspec/changes/archive/2026-12-16-ops-009-image-deployment/`, `docs/ci-cd/auto-deploy-backlog.md` Change 3 |
| `ops-010-first-live-image-release` | Done | Perform the first verified production cutover to a GHCR digest, measure the happy path and preserve recovery evidence; intentional rollback drills are deferred | `openspec/changes/archive/2026-12-17-ops-010-first-live-image-release/`, `docs/ci-cd/auto-deploy-backlog.md` Change 4 |
| `ops-011-auto-deployment` | Done | Added restricted GitHub SSH access and the automatic release trigger after a verified `master` publish; pre-merge checks recorded, with the Linux/Docker `deploy-check.sh --core` manual gate deferred to High-priority `manual-008-deploy-check-core-ops-011` in `docs/manual-testing-backlog.md` | `openspec/changes/archive/2026-12-17-ops-011-auto-deployment/`, `openspec/specs/automatic-image-deployment/spec.md`, `docs/ci-cd/deployment.md` |
| `ops-012-first-automatic-release` | Done | Verify the first automatic production release after `ops-011` merges and record its timing baseline | `openspec/changes/archive/2026-12-18-ops-012-first-automatic-release/`, `docs/ci-cd/deployment.md` §8d |
| `ops-013-release-verification` | Done | Verified the second automatic release, disposable recovery matrix and operations runbook | `openspec/changes/archive/2026-12-19-ops-013-release-verification/`, `docs/ci-cd/auto-deploy-backlog.md` Change 7 |
| `ops-014-local-docker-wsl-tooling` | Proposed | Install and verify WSL2 + Docker Desktop on the Windows 11 workstation so the full test suite (`docker/compose.test.yml` + `uv run pytest`, including the `flock`-dependent host tests) runs locally before commits, as AGENTS.md §8 prescribes; also the prerequisite for eventually running `ops/tests/deploy-check.sh --core` (`manual-008`) locally | `AGENTS.md` §8, `docs/manual-testing-backlog.md` |
| `ops-015-automatic-deployment-closure-report` | Done | Aligned current automatic-deployment documentation and published the completed initiative report | `openspec/changes/archive/2026-12-19-ops-015-automatic-deployment-closure-report/`, `docs/reports/automatic-deployment-completion-2026-12-19.md` |
| `ops-016-production-provider-activation` | Done | Complete the post-merge production provider activation: apply the documented deployment configuration, enable provider access on the VPS, verify the running digest and outbound access, and record the HTTPS title-search and bounded Q&A results for `manual-010-live-production-activation` | `openspec/changes/archive/2026-12-21-ops-016-production-provider-activation/`, `docs/ci-cd/deployment.md`, `docs/manual-testing-backlog.md` |
| `ops-017-automatic-demo-deployment` | Done | One-button demo release foundation: audited the actual workflow and host semantics, built and packaged the tested demo artifact, delivered it through a restricted forced-command channel separate from the API key, and published from a verified staging directory under the host lock with the atomic switch; manual release wiring and HTTPS verification were split into `ops-018-react-production-release` (DEP-001-DEP-004 foundation) | `openspec/changes/archive/2026-12-24-ops-017-automatic-demo-deployment/`, `openspec/specs/demo-artifact-delivery/spec.md`, `openspec/specs/demo-hosting/spec.md`, `docs/ci-cd/automatic-demo-deployment-backlog.md` |
| `ops-018-react-production-release` | Done | _Archived 2026-12-25._ Wired manual release path: narrow publish operation, `workflow_dispatch` delivery/publish through the `react-production` Environment contract, post-switch HTTPS verification and run summary, operator runbook/staging cleanup/retention; the live activation and authorized release evidence were split to `ops-020-react-demo-live-release` (scope decision 2026-12-25) | `openspec/changes/archive/2026-12-25-ops-018-react-production-release/`, `openspec/specs/demo-artifact-delivery/spec.md`, `docs/ci-cd/react-demo-release.md` |
| `ops-019-selective-demo-release` | Done | _Archived 2026-12-26._ Implemented selective automatic API/demo release selection and orchestration from per-component last-deployed state (demo only, API only, both with API first, or neither), fail-closed state validation/stale rejection, reusable automatic demo release with rollback wiring and separate reporting, verified with offline unit/workflow-contract tests; live selective-release acceptance, state seeding and updated trigger installation are deferred to `ops-022-selective-demo-release-live-acceptance` | `openspec/changes/archive/2026-12-26-ops-019-selective-demo-release/`, `openspec/specs/automatic-demo-deployment/spec.md`, `openspec/specs/automatic-image-deployment/spec.md` |
| `ops-020-react-demo-live-release` | Done | _Archived 2026-12-26._ Brought the manual demo release live: installed the updated root-owned trigger, renamed artifact helper and publisher copy on the VPS, activated demo hosting per runbook §7a, configured `react-production`, published and verified two React releases (`ef8150f...`, `9e2f542...`), exercised rollback and restore with API/database invariants unchanged, and recorded requested/served SHA, timings and runbook corrections; task 3.2 negative checks deferred to `ops-021-react-trigger-negative-checks` | `openspec/changes/archive/2026-12-26-ops-020-react-demo-live-release/`, `docs/ci-cd/react-demo-release.md`, `docs/ci-cd/deployment.md` §7a |
| `ops-021-react-trigger-negative-checks` | Proposed | _medium priority._ Deferred from `ops-020` task 3.2: run the documented invalid-command checks through the dedicated `github-react-production` key channel (arbitrary text, malformed `publish`, absent staged archive), verify refusal without switching the live demo or affecting the API deployment channel; direct forced-command refusal checks already passed in `ops-020` task 2.1 and both authorized React releases used the channel successfully | `openspec/changes/ops-020-react-demo-live-release/tasks.md`, `docs/ci-cd/react-demo-release.md` §1 |
| `ops-022-selective-demo-release-live-acceptance` | Done | _Archived 2027-01-01._ Completed the live demo rollback and restore through the restricted channel; verified served manifests and login, readiness/database connectivity, and unchanged API image and Alembic revision. Also recorded transferred MT20 Math Tutor acceptance evidence. State seeding and trigger installation remain evidenced by `ops-023`; failure drills, frontend-only/docs-only evidence, cleanup/retention and sign-off moved to `ops-028`. | `openspec/changes/archive/2027-01-01-ops-022-selective-demo-release-live-acceptance/`, `docs/ci-cd/react-demo-release.md` §4, `openspec/changes/archive/2026-12-26-ops-019-selective-demo-release/tasks.md`, `openspec/changes/archive/2026-12-29-feature-033-math-tutor-acceptance/tasks.md` |
| `ops-023-math-demo-live-acceptance` | Done | _Archived 2026-12-26._ Proved additive migration `20261226_0001` on Neon dev with candidate and previous API images; ran the guarded `--rollback-compatible` release with smoke disabled; activated the exact HTTPS Origin and bounded budget (3 per tester / 20 globally, provider spend ceiling 20 ₽); published matching demo `f13bb08...`; verified two-tester live calls/usage/history isolation, quota `429`, revocation `401` and flag-off `404`; refreshed selective release-state artifacts; committed the production root logging-handler fix. The deferred destructive demo/API rollback and post-deploy aggregate/log verification completed in archived `ops-025-math-demo-post-release-qa` | `openspec/changes/archive/2026-12-26-ops-023-math-demo-live-acceptance/`, `docs/ci-cd/deployment.md` §7a, `docs/capabilities/math-tutor/technical-ui-sprint.md` TUI-006 |
| `ops-024-math-demo-smoke-limit-increase` | Proposed | _medium priority; only after `ops-023` live acceptance succeeds and the owner confirms normal operation._ Raise the demo fixed-model-smoke hard lifetime caps from 3 attempts per tester / 20 globally to at least **10 per tester / 50 globally**, with a reviewed code/config/spec update and tests; keep the per-call 8 s/128-token bounds, no automatic retry, global concurrency bound, safe failure accounting, redacted monitoring and provider-side spend ceiling guidance. Do not activate or raise limits during `ops-023`; bump the caps and document the approved spend ceiling only in this follow-up change. | `openspec/changes/archive/2026-12-26-feature-036-math-demo-model-record/`, `app/core/config.py`, `docs/ci-cd/deployment.md` §7a |
| `ops-025-math-demo-post-release-qa` | Done | _Archived 2027-01-02._ Deferred production log/aggregate and guarded API rollback/restore QA passed with redacted evidence and no provider calls: `demo_sign_in` logging verified; Neon `main` reported 4 successful records, 0 unknown usage, 240/268 tokens; guarded rollback and restore preserved schema, image/revision, demo SHA and interaction rows; rollback release smoke passed 12/12 with smoke disabled. Demo rollback/restore is covered by archived `ops-022`; the `demo_model_smoke` log-line check remains in `manual-014`. | `openspec/changes/archive/2027-01-02-ops-025-math-demo-post-release-qa/`, `docs/ci-cd/deployment.md` §7a |
| `ops-026-math-tutor-demo-gateway-qa` | Done | _Archived 2026-12-29._ Expanded local QA for the Math Tutor demo gateway: two-account isolation, token/audience/API-key/cookie guards, real migrated-account suspension/reactivation/revocation/expiry, exact Origin, strict bodies/errors, limits/expiry recovery, concurrent creation/question races and privacy/no-store/log checks. Focused gate: 13 QA tests, 183 math/session/tester tests passed; no provider, Neon or VPS access. | `openspec/changes/archive/2026-12-29-ops-026-math-tutor-demo-gateway-qa/`, `docs/capabilities/math-tutor/mvp-0.1-todo.md` |
| `ops-027-ci-postgres-pull-fallback` | Done | _Archived 2026-12-29._ Recovered disposable PostgreSQL startup from ECR Public image-pull throttling with a bounded Docker Hub fallback, health gate and unconditional cleanup; updated CI contract tests and the continuous-integration spec. | `openspec/changes/archive/2026-12-29-ops-027-ci-postgres-pull-fallback/`, `.github/workflows/ci.yml` |
| `ops-028-selective-release-extended-qa` | Proposed | _medium priority._ Extended live QA deferred from `ops-022` when its scope was trimmed to the minimal rollback drill (2026-12-29): authorized frontend-only and docs-only selective releases with no API/database impact evidence, disposable failure/recovery drills (a failing API deploy never switches the demo; a failing demo publication restores the previous pointer), staging cleanup and retention evidence, and the operational-readiness sign-off. The combined-release happy path runs automatically on every eligible `master` push, and the channel rollback/restore drill is covered by `ops-022`. | `openspec/changes/archive/2026-12-26-ops-019-selective-demo-release/tasks.md`, `docs/ci-cd/react-demo-release.md` §7 |
| `ops-029-math-tutor-question-context-qa` | Proposed | _medium priority; separate minimal manual QA slice._ After the `feature-040` offline implementation, run the minimal owner-approved manual verification: one bounded live model question (for example whether multiplying both sides by 4 is appropriate) checking a reviewed non-degraded operation explanation with observed request/usage and `cost=null` (or an explicit owner-approved exception), and optionally one local-frontend/VPS check of the operation guidance. Record only redacted outcome/request/tool/duration/usage/cost evidence; no automatic retry, no live provider calls in CI and no VPS/provider configuration change without separate approval. | `openspec/changes/archive/2027-01-02-feature-040-math-tutor-question-context/tasks.md`, `docs/capabilities/math-tutor/api-contract.md` |

Row template:

```md
| `ops-001-short-name` | Proposed | Environment, deploy, monitoring or tooling outcome | `README.md` or runbook link |
```

## Later stages

MVP 0.2 has a stage plan — `docs/MVP_0.2_BACKLOG.md` — and `feature-011`
is complete; `feature-012` is its next Platform candidate. The CAP-001
architecture audit and `feature-021`–`026` are complete — the Q&A API (M4) is
delivered with its live gates `manual-009` and `manual-010` passed, and the
trace/usage observability of M5 (MOV-011–012) is delivered with its local
full-suite run deferred to `manual-011` until Docker lands (`ops-014`). The next
backend candidates are cost (MOV-013) and then M6 final acceptance. The stage
plan holds the remaining candidate changes and their order; only one Proposed
row becomes In Progress at a time. Proposed `feature-027-movie-demo-local-client`
makes the local React slice explicit; it may proceed against the existing Q&A
contract while the remaining M5–M6 backend work runs, but UI deployment and
invited testers wait for v0.1 acceptance and gateway security checks. MVP 0.3
through MVP 0.5 are described in `docs/capabilities/researcher/roadmap.md` but are **not** broken down
into changes yet. Do not pre-create rows for later stages.

The approved first Product Track MVP is CAP-001 Movie Research v0.1; its
[stage backlog](../docs/capabilities/movie-research/cap-001-movie-research-v0.1-backlog.md) and
[integration audit plan](../docs/architecture/architecture-audit-backlog.md) are planning
documents. Add change-sized rows here only when their scope and order are ready for
promotion. The Product Track can start before Platform MVP 0.3 finishes, subject to
its specific dependencies and the one-active-change rule.

## Promotion checklist

1. Re-read this backlog and run `openspec list` to confirm the item is not already
   in flight.
2. Confirm the lowest unused ID for its prefix and keep that exact kebab name.
3. Split the item if it is larger than one change.
4. Create the change with the OpenSpec propose workflow (`/openspec-propose`). The
   change directory must use the backlog ID as its name.
5. Set the row to `In Progress`.
6. Implement and verify through the normal OpenSpec flow.
7. Archive the change, then set the row to `Done`.

If the work is abandoned, set the row to `Dropped` and write the reason in the
Scope column; do not silently delete history.

## Hygiene

- Keep rows one line long. Requirements, design, and tasks belong in the change,
  not here.
- Do not restate current behavior — that is what `openspec/specs/` is for.
- Link to an existing spec, README section, AGENTS section, or issue. Do not invent
  references.
- Before each proposal, check for duplicates and merge overlapping rows.
- Never put secrets, credentials, or production hostnames with credentials here.
- A backlog row does **not** authorize a code change. Only an OpenSpec change does.
