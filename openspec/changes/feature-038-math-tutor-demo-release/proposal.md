# Proposal

## Why

Math Tutor v0.1 has completed its implementation, product acceptance, gateway QA, selective rollback evidence, and post-release QA, but its product backlog still records the controlled release and closure as unfinished. MATH-010 is the remaining product gate; it needs one controlled production-readiness decision, hosted verification, and evidence-backed closure using the existing release paths.

## What Changes

- Reconcile the current Math Tutor v0.1 backlog and status documents with completed `ops-022` and `ops-025` evidence, and mark this change In Progress while it is active.
- Verify production release preconditions and record the current API digest/revision, demo source SHA, database revision, health, feature configuration state, and serving topology without exposing secrets.
- Confirm the release candidate, API/demo compatibility, explicit enablement state, owner authorization, and documented rollback path before any production mutation.
- Complete the approved hosted release or verify that the already-served version is the approved release candidate; run the documented release and Math Tutor HTTPS smoke checks and record redacted results and deployed identities.
- Close MATH-010 and update the Math Tutor product status only after all release evidence passes; leave unrelated `ops-028` extended selective-release QA outside this product gate.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Existing API, demo access, client, hosting, and deployment requirements already define the behavior and release paths. This change adds no system behavior or contract; `.openspec.yaml` sets `skip_specs: true`.

## Impact

- **Affected layers:** `deploy`, `docs`.
- **Systems:** existing Math Tutor demo/API, existing React and API release workflows, VPS deployment runbooks, Math Tutor product backlog and progress documents.
- No application code, API contract, database schema, provider setting, quota, account, or release mechanism is added or changed.
- **Out of scope:** Math Tutor v0.2 learner UX (`feature-039`), new Math Tutor behavior, new schema or worker topology, provider/model calls, `ops-028` extended selective-release QA, and changing the production Math Tutor enablement state without explicit owner authorization.
