# Proposal

## Why

The verified Math Tutor engine cannot yet serve a learner: it has no bounded session, stable REST contract, or deterministic hint flow. This change makes the first useful exercise flow available to any authorized API client while keeping model questions explicitly unavailable until a later slice.

## What Changes

- Add a disabled-by-default Math Tutor session service with a server-generated exercise, independent bearer token, bounded lifetime and message budget, revision checks, and safe state snapshots.
- Expose three additive API-key-protected operations under `/api/v1/math-tutor/sessions`: create, read, and send a `step`, `hint`, or `question` message.
- Use the existing exact engine for step verdicts, reviewed two-level hint templates, and a fixed, clearly labelled `fallback` for free questions; no model call or simulated explanation occurs.
- Specify 409/429 behavior using the existing shared error envelope and verify the full offline create → wrong step → hint → accepted step → solved flow.

Out of scope: demo routes and React UI (`feature-032` and `feature-031`), model tools and live explanations (`feature-030`), database persistence or migration, hosted enablement, and release acceptance (`feature-033`). The direct API remains usable by external clients without the demo gateway.

## Capabilities

### New Capabilities

- `math-tutor-session-api`: bounded exercise sessions, protected REST operations, deterministic feedback and question fallback.

### Modified Capabilities

None. The existing error envelope and fallback `http_error` code apply to new 409/429 statuses.

## Impact

Affected layers: `api`, `auth`, `research` (product service core), `docs`. Add configuration, schemas, API routes, in-memory session service, and focused tests. No existing Research/Movie endpoint or database schema changes. The feature flag remains off by default, so the new routes fail closed until explicitly enabled.
