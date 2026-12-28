# Proposal

## Why

The Math Tutor engine, session API, and tester-bound demo gateway are ready, but invited testers still have no browser exercise flow. A local browser pilot is the next product gate before adding model-assisted questions.

## What Changes

- Extend the existing `/demo/` React page with exercise creation, step submission, hints, and a clearly labelled fixed question fallback.
- Show the current equation, level, feedback, remaining turns, solved state, and accessible loading and error states.
- Reconcile stale revisions and ambiguous failures through a read before any deliberate retry; offer a new exercise after expiry or restart.
- Keep the Math session token and display-only conversation in browser memory, clear them when tester access changes, and use only the protected same-origin demo routes.
- Add offline client checks for the flow, access changes, credential boundary, and recovery.

Out of scope: model-generated tutoring, new backend endpoints or schema, hosted release, and full MT01–20 acceptance. This change targets the client/auth boundary; the existing API and gateway contracts remain unchanged.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `demo-client`: Add the protected Math Tutor exercise and recovery behavior to the existing technical demo page.

## Impact

- Layer: `auth` at the browser/gateway boundary; client code in `demo/` and its offline tests.
- Uses the existing `/api/demo/v1/math-tutor/*` routes and tester session; no Python API, database migration, provider configuration, or deployment change.
