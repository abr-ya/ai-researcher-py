# Design

## Context

See `proposal.md` for the motivation. The archived `feature-025` change and current `movie-research-api` spec define the public Q&A route. `manual-009` and `manual-010` record successful live and production HTTPS checks. The current Q&A response contains `answer` and `sources`; M5 trace, usage and cost fields are planned but absent. `openspec list` has no active change at the start of this work.

## Goals / Non-Goals

**Goals:** Make present-tense planning statements match verified behavior, identify the next backend work, and distinguish permitted local UI development from later release gates.

**Non-Goals:** Define the M5 wire schemas, implement a UI or gateway, relax production security, or declare CAP-001 v0.1 complete.

## Decisions

- Correct only current-facing roadmap and backlog statements. Keep archived changes and dated test evidence as historical records. The existing OpenSpec specs and published API contract remain authoritative for present behavior.
- Put one proposed High-priority `feature-026` trace-and-usage row in the OpenSpec backlog. Trace and usage share execution observations; cost depends on their output and stays in the product stage backlog until its scope is ready for promotion. M6 stays there as well.
- Permit local React and Vite development against the existing Q&A contract while M5 and M6 run. Use mocked responses first; any real API integration must pass through a loopback-only development server/proxy that holds the key server-side. The browser sends no backend API key. The production gateway, rate limits and public rollout remain separate proposed work.
- Treat M5 fields as unavailable until their own OpenSpec changes ship. A client may plan optional presentation, but cannot require trace, usage or cost from the current API. Keep UI deployment and invited-tester acceptance behind completed v0.1 backend acceptance and the reviewed gateway/security checks.

## Risks / Trade-offs

- [Local dev becomes mistaken for a release] → Label local UI work as development only and leave deployment/tester gates explicit.
- [A backend key leaks through Vite configuration or browser traffic] → Keep it outside `VITE_*` and client source, inject it only server-side for allowlisted requests, and require built-asset and browser-traffic checks before release.
- [A proposed backlog row is mistaken for active implementation] → Keep `feature-026` `Proposed`; only this documentation change is `In Progress` until archived.

## Migration Plan

Documentation only. No deployment, data migration or runtime rollback is needed. A factual correction can be reverted with the documentation commit.
