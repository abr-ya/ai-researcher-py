# Planned Work Report — 2026-12-26

Status: Planning reference | Repository: `ai-researcher-py` | Date: 2026-12-26

This report is a separate view of what is still planned, with feature/change IDs taken from
`openspec/backlog.md`, the capability backlogs and the stage plans. It contains no secrets.
OpenSpec (`openspec/backlog.md` and `openspec list`) remains authoritative; proposed items
are promoted one active change at a time.

## 1. Current change state

- No active OpenSpec change is present after archiving
  `2026-12-26-ops-019-selective-demo-release` (selective release implementation + offline
  tests + spec sync are complete).
- `ops-020-react-demo-live-release` and `ops-019-selective-demo-release` are archived.
- The next deployment task is `ops-022-selective-demo-release-live-acceptance`
  (backlog, Proposed, medium priority); `ops-021-react-trigger-negative-checks` remains a
  smaller separate medium-priority follow-up.
- Current `master` contains the selective workflow, state seeding workflow and
  rollback-capable React trigger. GitHub Actions state artifacts are seeded; the first
  reconciliation selective release / live acceptance is the remaining deployment work.

## 2. Deployment, CI/CD and platform operations candidates

| ID | Status / priority | Scope | Source |
|---|---|---|---|
| `ops-022-selective-demo-release-live-acceptance` | Proposed, medium; **next deployment task** | Live acceptance for selective releases: verify the already seeded API/demo state artifacts and installed rollback-capable React trigger, authorized real frontend-only/docs-only/combined selective releases, live HTTPS smoke/rollback and restore evidence, staging cleanup/retention evidence, disposable failure/recovery checks, operational-readiness sign-off | `openspec/backlog.md`; `docs/ci-cd/automatic-demo-deployment-backlog.md` DEP-006–DEP-007 |
| `ops-021-react-trigger-negative-checks` | Proposed, medium | Run documented invalid-command checks through the dedicated `github-react-production` forced-command key (arbitrary text, malformed `publish`, absent staged archive), verify no demo switch/API impact | `openspec/backlog.md`; `docs/ci-cd/react-demo-release.md` §1 |
| `ops-014-local-docker-wsl-tooling` | Proposed | Install/verify WSL2 + Docker Desktop on Windows 11 workstation for local full test suite/deploy-check; also prerequisite to closing `manual-011` local suite run | `openspec/backlog.md`; `docs/manual-testing-backlog.md` |
| `debt-003-shared-host-ssh-hardening` | Proposed, medium | Decide/apply host-wide SSH/firewall hardening for shared VPS without cutting off other projects | `openspec/backlog.md`; `docs/ci-cd/deployment.md` §1/§4 |
| `manual-011-local-suite-feature-026` | Pending | Local full-suite run after Docker/WSL tooling is available (CI already runs the suite) | `docs/manual-testing-backlog.md` |
| `manual-007-bounded-statement-on-production` | Pending | Production check of bounded statement timeout (`pg_sleep` + `/api/v1/research`) | `docs/manual-testing-backlog.md` |
| `ops-006-custom-domain-https` | Proposed, optional | Buy a domain, DNS, Let's Encrypt cert, update `server_name`/cert paths; no stage depends on it | `openspec/backlog.md`; `docs/ci-cd/https-without-domain.md` |
| `research-001-search-provider-evaluation` | Proposed | Evaluate/select a search provider for Platform MVP 0.3; no code | `openspec/backlog.md`; `docs/capabilities/researcher/roadmap.md` |
| `research-003-model-quality-cost-comparison` | P2 deferred | Compare models if quality/cost qualification needs it; $5 budget cap | `docs/MVP_0.2_BACKLOG.md` |

## 3. Math Tutor technical UI sprint and Math Tutor v0.1

Technical sprint (Product Track, before Math Tutor v0.1):

- `feature-034-math-demo-react-shell` — Done (TUI-001: standalone React shell).
- `feature-035-math-demo-access-hosting` — Done/archived (TUI-002–003: testers, sessions,
  protected same-origin gateway, versioned hosting; later plaintext tester key/throttle/log
  revision included).
- `feature-036-math-demo-model-record` — **Proposed**, next product feature for the sprint:
  TUI-004 bounded feature-gated fixed model smoke, TUI-005 Alembic interaction records and
  per-tester attribution/usage display, TUI-006 hosted acceptance with multiple testers,
  revocation/limits/rollback evidence. Source: `docs/capabilities/math-tutor/technical-ui-sprint.md`.

Math Tutor v0.1 product changes (Proposed, after the technical sprint; product task labels
`MATH-xxx` are labels, not OpenSpec IDs):

| OpenSpec candidate | Product tasks | Scope | Source |
|---|---|---|---|
| `feature-028-math-tutor-engine` | MATH-001–003 | Restricted exact parser, seeded exercise generator, deterministic step equivalence/completion; offline tests; no public route | `docs/capabilities/math-tutor/mvp-0.1.md` |
| `feature-029-math-tutor-session-api` | MATH-004–005 | Feature-gated bounded sessions, safe hint policy, schemas, authorized create/read/message routes | `docs/capabilities/math-tutor/api-contract.md` |
| `feature-030-math-tutor-question-intents` | MATH-006–007 | Text provider question-name intent classification, safe template responses, quotas and privacy-safe observations | `docs/capabilities/math-tutor/mvp-0.1.md` |
| `feature-031-math-tutor-demo-client` | MATH-008 | Extend technical React Tutor page with product exercise flow, browser recovery and offline checks | `docs/capabilities/math-tutor/backlog.md` |
| `feature-032-math-tutor-demo-gateway` | MATH-008 infra | Extend same-origin gateway to product Tutor routes: session secret, quotas, budget, bypass/concurrency tests | `docs/capabilities/math-tutor/backlog.md` |
| `feature-033-math-tutor-demo-release` | MATH-009–010 | Independent versioned static UI release/rollback, closed remote browser acceptance, bounded live question smoke, Research/Movie regression and release evidence | `docs/capabilities/math-tutor/mvp-0.1.md` |

Deferred Math product work: MATH-101 full fraction arithmetic, MATH-102 percentages,
MATH-103 adaptive generator, MATH-104 durable history, MATH-105 teacher view,
MATH-106 controlled open-ended explanations, MATH-107 public scaling/privacy.

## 4. Movie Research (CAP-001)

- CAP-001 v0.1 is in progress; title search, grounded Q&A, trace and usage are live.
  Remaining v0.1 product tasks are labeled, not OpenSpec change IDs:
  - `MOV-013` — defensible cost; prefer provider-reported cost otherwise documented
    estimate from model/tariff/currency/date/tokens; patterns for known/zero/unknown/
    multiple-call/partial failure;
  - `MOV-014` — full acceptance/regression matrix (tests, Ruff, OpenAPI, Research/health/error,
    secret checks, OpenSpec validation);
  - `MOV-015` — approved release and remote demonstration; evidence and archive.
- `feature-027-movie-demo-local-client` — **Proposed** CAP-001 v0.2 local React/TypeScript/
  Vite client (DMO-001–004): Q&A contract fixtures, question/answer/sources UI, loopback-only
  development proxy keeping API key server-side; no VPS hosting/tester access/production
  gateway. Reuse shared shell if available. Source:
  `docs/capabilities/movie-research/cap-001-movie-research-v0.2-ui-backlog.md`.
- Hosted Movie UI/v0.2 acceptance remains gated on v0.1 final acceptance and separate
  gateway/security changes (DMO-005–007 candidates).

## 5. Platform MVP 0.2 candidate stage plan

From `docs/MVP_0.2_BACKLOG.md` (stage plan; candidate IDs are not yet all promoted to the
OpenSpec backlog; `feature-010`, `feature-011`, `feature-021`–`026`, `debt-001`, `ops-003`,
`ops-004` are done/archived):

| Candidate | Scope |
|---|---|
| `feature-012-prompt-management` | Versioned research prompt files/message assembly and snapshot tests |
| `feature-013-research-run-persistence` | Alembic migration, repository, schemas for `research_runs`; archive-preserving DELETE semantics |
| `feature-014-research-execution-service` | Atomic run registration, no DB transaction during provider call, concurrent run guard/orphan policy |
| `feature-015-run-api` | `POST /api/v1/research/{id}/run`, run listing/read routes with auth/error contract |
| `feature-016-llm-error-handling` | Safe error mapping/statuses, failed-run persistence, bounded no-retry policy |
| `feature-017-usage-cost-control` | Atomic PostgreSQL limits and budgets, concurrency/daily/monthly caps, currency policy |
| `feature-018-result-format` | Markdown/text result contract; structured JSON moves to MVP 0.3 |
| `feature-019-observability` | Minimal structured logs with safe fields |
| `feature-020-ai-integration-tests` | Offline fake/mock and disposable PostgreSQL integration/regression tests |
| `ops-005-release` | Platform MVP 0.2 release: smoke gate, one bounded live call, persistence/HTTPS evidence, docs/report/tag |

## 6. Suggested execution order

1. **Finish deployment activation:** `ops-022-selective-demo-release-live-acceptance`
   (seed state already prepared; run the controlled first reconciliation and live selective
   acceptance evidence), then `ops-021` negative checks when convenient.
2. **Product technical sprint:** `feature-036-math-demo-model-record` (TUI-004–006).
3. **Math Tutor v0.1 slices:** `feature-028` → `feature-029` → `feature-030` →
   `feature-031`/`feature-032` → `feature-033`, with the technical UI gateway/hosting reused
   where approved.
4. **Movie v0.1 closure:** `MOV-013` cost → `MOV-014` acceptance → `MOV-015` release/archive.
5. **Platform MVP 0.2:** promote `feature-012` onward once prioritized; optionally
   `feature-027` local Movie client can run in parallel when the one-active-change slot
   allows.
6. **Operations maintenance:** `debt-003` host hardening, `ops-014` local Docker/WSL,
   `manual-011`, `manual-007`, optional `ops-006` custom domain and `research-001` search
   provider evaluation for MVP 0.3.
