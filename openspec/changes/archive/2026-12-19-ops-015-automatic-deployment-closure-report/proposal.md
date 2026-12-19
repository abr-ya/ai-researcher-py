# Proposal

## Why

The automatic deployment initiative is complete, but some current-facing documentation still describes the old manual, source-built release as the normal path. A dated completion report is also missing for the seven-change initiative, making its verified outcome and remaining limits hard to find.

## What Changes

- Align current release descriptions in `AGENTS.md`, `README.md` and the automatic deployment roadmap/backlog with the deployed workflow and its manual fallback.
- Publish a dated completion report in `docs/reports/`, following the existing report naming pattern, with the delivered path, evidence, limits and handoff.
- Link the report from the relevant documentation indexes while preserving earlier dated reports as historical records.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. This docs-only change sets `skip_specs: true`; published behavior remains unchanged.

## Impact

Affected layers: `docs`, with factual references to `ci` and `deploy`. No application code, workflow, API, database schema, secrets or production configuration changes. Out of scope: a new deployment interface, monitoring, production failure drill, key rotation and updates to historical reports.
