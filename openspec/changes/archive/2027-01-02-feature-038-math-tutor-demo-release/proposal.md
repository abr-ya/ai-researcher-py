# Proposal

## Why

Math Tutor v0.1 has completed its implementation, product acceptance, gateway QA, selective rollback evidence, and post-release QA, but its product backlog still records the controlled release and closure as unfinished. MATH-010 is the remaining product gate; it needs one controlled production-readiness decision, hosted verification, and evidence-backed closure using the existing release paths.

## What Changes

- Reconcile the current Math Tutor v0.1 backlog and status documents with completed `ops-022` and `ops-025` evidence, and mark this change In Progress while it is active.
- Verify production release preconditions and record the current API digest/revision, demo source SHA, database revision, health, feature configuration state, and serving topology without exposing secrets.
- Confirm the release candidate, API/demo compatibility, explicit enablement state, owner authorization, and documented rollback path before any production mutation.
- Accept the approved already-served version using the documented hosted acceptance and same-day release smoke evidence; record redacted results and deployed identities.
- Place the active Math Tutor step form and help controls immediately after the remaining-message and hint counts, before the bounded dialogue, in the React demo.
- Close MATH-010 and update the Math Tutor product status from the accepted served pair and completed release evidence. The local visual reorder follows normal frontend delivery after merge and is not a product-release gate; leave unrelated `ops-028` extended selective-release QA outside this product gate.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

`demo-client`: update the active workspace reading order so the step form and help controls appear between the remaining counts and dialogue. Existing API, access, hosting, and deployment contracts remain unchanged.

## Impact

- **Affected layers:** `deploy`, `docs`, `demo`.
- **Systems:** existing Math Tutor demo/API, existing React and API release workflows, VPS deployment runbooks, Math Tutor product backlog and progress documents.
- Only React demo layout code changes; no API contract, database schema, provider setting, quota, account, or release mechanism changes.
- **Out of scope:** further Math Tutor v0.2 learner UX work, hint or free-question behavior changes, new schema or worker topology, provider/model calls, `ops-028` extended selective-release QA, and changing the production Math Tutor enablement state without explicit owner authorization.
