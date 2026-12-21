# Proposal

## Why

The CAP-001 planning documents still describe Movie Q&A as unimplemented even though its public contract and production HTTPS checks are complete. They also gate all demo UI work on final v0.1 acceptance, which obscures the decision to begin local React development while M5 and M6 continue.

## What Changes

- Correct current-status statements in the roadmap and CAP-001 v0.1/v0.2 backlogs using the archived Q&A and production activation evidence.
- Identify M5 as the next CAP-001 backend stage, give its first trace-and-usage change High priority, and keep later M5/M6 work in the stage backlog until promoted one change at a time.
- Allow local React development against the existing `answer` and `sources` contract, while keeping UI deployment and invited-tester access gated on v0.1 acceptance and a protected gateway.
- Record that the backend API key remains server-side in both development and production, with a built-asset and browser-traffic check before any UI release.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. This documentation-only change sets `skip_specs: true`; published service behavior is unchanged.

## Impact

Affected layer: `docs`. Files: `docs/ROADMAP.md`, both CAP-001 product backlogs, and `openspec/backlog.md`. No application code, API contract, CI, deployment configuration, provider key, or production state changes. Frontend implementation and a public UI release are out of scope.
