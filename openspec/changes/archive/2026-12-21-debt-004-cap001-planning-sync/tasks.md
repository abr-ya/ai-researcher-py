# Tasks

## 1. Correct CAP-001 status and stage sequence

- [x] 1.1 Update `docs/ROADMAP.md` and the CAP-001 v0.1 product backlog to describe the released Q&A contract and passed live gates, while keeping M5/M6 and the definition of done open. Verify the claims against `openspec/specs/movie-research-api/spec.md`, `docs/api-contract.md`, and the archived `feature-025`/`ops-016` evidence.
- [x] 1.2 Update the CAP-001 v0.2 UI backlog to permit local React/Vite development now using the existing `answer` and `sources` contract, while reserving UI deployment and invited testers for v0.1 acceptance and gateway/security checks. Verify that every current Q&A field claim matches `docs/api-contract.md` and that no paragraph requires planned M5 fields from today's API.

## 2. Make the next work and security boundary explicit

- [x] 2.1 Add only the next M5 trace-and-usage change as a Proposed High-priority row in `openspec/backlog.md`, keep cost and M6 in the product stage backlog, and mark this docs change In Progress. Verify IDs are unused and `openspec list --json` agrees with the active row.
- [x] 2.2 Document the development-only server-side API-key path and release checks in the UI backlog: mocked responses first, a loopback-only allowlisted proxy for real calls, no backend key in client source, `VITE_*`, built assets or browser traffic. Verify the text separates local development from the production gateway and contains no credential value.

## 3. Integration review

- [x] 3.1 Check changed Markdown links, `openspec validate debt-004-cap001-planning-sync --strict`, and `git diff --check`; record results and confirm no runtime, spec, API contract or deployment file changed.

## Workflow follow-up

- Obtain commit approval before committing this documentation change.
- Archive after review and mark its backlog row Done; the next CAP-001 work is the proposed High-priority M5 trace-and-usage change.

## Verification

2026-12-21: Compared the revised current-status claims with the published
`movie-research-api` spec, `docs/api-contract.md`, archived `feature-025` and `ops-016`
task evidence, and passed `manual-009`/`manual-010` records. The current Q&A response
contains `answer` and `sources`; the M5 fields remain planned. `feature-026` is the
lowest unused feature ID and is `Proposed`; `openspec list --json` shows only this
documentation change active. A local Markdown link check over the four changed
current-facing documents found **47 links, 0 missing**. `openspec validate
debt-004-cap001-planning-sync --strict` and `git diff --check` passed. Only planning
Markdown and this docs-only change's artifacts were edited; no runtime, spec, API
contract or deployment file changed.
