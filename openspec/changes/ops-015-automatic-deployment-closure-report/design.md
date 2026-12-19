# Design

## Context

See `proposal.md` for the motivation. `ops-007` through `ops-013` are archived, and the automatic `master` release path is documented in `docs/ci-cd/deployment.md` §8d. The existing report conventions are `docs/reports/ops-011-auto-deployment-2026-12-17.md` and `docs/mvp-0.1-report-2026-12-13.md`.

## Goals / Non-Goals

**Goals:** Give readers one current summary and a dated, evidence-backed completion report without rewriting earlier as-of records.

**Non-Goals:** Change the release workflow, credentials, application behavior, production state or historical evidence.

## Decisions

- Use `docs/reports/automatic-deployment-completion-2026-12-19.md`: the existing `docs/reports/` folder holds the earlier feature report, and a topic/date name makes the initiative report distinct from a single change report. A root `docs/` report was considered, but that path is established for the MVP stage report rather than the CI/CD initiative.
- Correct current-facing statements in `AGENTS.md` and `README.md`; label the roadmap's 2026-12-16 inventory as a historical baseline and add a current completion pointer. Preserve the old MVP 0.1 report and `ops-011` feature report as dated snapshots.
- Use archived OpenSpec tasks, the deployment runbook and successful GitHub runs as evidence. State which outcomes were checked live and which failure paths were exercised only on disposable infrastructure. Avoid a new production drill.

## Risks / Trade-offs

- [A dated report becomes stale] → Keep behavior in OpenSpec and operations in the runbook; the report records evidence as of its date and links to those maintained sources.
- [A workflow success is mistaken for an independent VPS audit] → Separate GitHub job success from the host and HTTPS checks recorded during `ops-013`.

## Migration Plan

Docs only. No rollout or rollback is needed beyond reverting the documentation commit if a factual error is found.
