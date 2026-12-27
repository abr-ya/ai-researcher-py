# Proposal

## Why

The direct Math Tutor API is usable, but invited testers cannot yet exercise it through the existing protected demo origin. This change adds the API bridge needed before the React browser pilot in `feature-031`.

## What Changes

- Add three `/api/demo/v1/math-tutor/sessions` operations for create, read, and message, reusing the direct API's strict schemas, session service, and safe responses.
- Require the existing gateway-supplied API key and a freshly verified demo tester cookie; bind every demo session to the tester's stable ID and the demo audience, in addition to its independent token.
- Limit each tester to three retained demo sessions and keep the existing global/session limits. Reject untrusted or missing `Origin` on mutations, and mark all demo Math responses non-cacheable.
- Verify one authenticated create → read → message flow and a small set of essential access/limit guards. Defer the expanded negative, expiry, and concurrency matrix to proposed medium-priority `ops-026-math-tutor-demo-gateway-qa` before hosted product release.

## Capabilities

### New Capabilities

- `math-tutor-demo-access`: Tester-bound Math Tutor session operations through the existing same-origin demo gateway, including limits and browser request protections.

### Modified Capabilities

None. Existing demo authentication and gateway requirements already apply to all demo routes; the direct Math Tutor contract is unchanged.

## Impact

Affected layers: `api`, `auth`, `docs`. The change touches demo routes, Math session admission, configuration for an exact allowed demo `Origin`, API documentation, and focused tests. It adds no database migration, model call, React screen, new gateway location, or VPS action. The existing direct API, Research/Movie APIs, and demo sign-in contract stay unchanged.
