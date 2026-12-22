# Proposal

## Why

The Math Tutor technical sprint needs a browser surface that can be built and checked independently before tester access, hosting, model calls, and persistence are added. No frontend exists in this repository yet, so the first change establishes the smallest reusable React shell and a Tutor page without changing the API service.

## What Changes

- Add a separate React, TypeScript, and Vite client module with a locked dependency set and repeatable local build.
- Add a Math Tutor page that clearly presents the coming fixed-question technical smoke flow, with safe loading, result, and error states driven by offline fixtures during this change.
- Keep future API requests relative to the demo origin so the later protected gateway can be added without shipping an API key to the browser.
- Add proportionate offline client checks for the page and build; document local startup.
- Out of scope: hosted deployment, tester accounts, production gateway, live model calls, interaction persistence, equation solving, and any change to existing REST contracts.

## Capabilities

### New Capabilities

- `demo-client`: Behavior of the independently built browser demo shell and its Math Tutor technical page.

### Modified Capabilities

None.

## Impact

- Affected layers: `docs`, `ci` (only local/build checks in this slice); no `api`, `db`, `auth`, or `research` changes. `deploy` is deferred to `feature-035`.
- New frontend module and lockfile; existing FastAPI image, API routes, and Python dependency lock remain unchanged.
- Future Movie UI may reuse the shell, but Movie-specific behavior is outside this change.
