# Design

## Context

See [proposal.md](proposal.md). The repository has no JavaScript client, package lock, frontend CI job, or static demo artifact. The FastAPI application and its production image must remain independently buildable. The technical sprint's access, gateway, hosting, model, and database steps are separate later changes.

## Goals / Non-Goals

**Goals:** Establish a small reproducible React/TypeScript/Vite module, a Math Tutor technical page, an offline preview of its states, and a secret-free CI build.

**Non-Goals:** A live API connection, login, production deployment, tutoring behavior, or a shared frontend framework beyond the one page now needed.

## Decisions

### Separate client directory and lockfile

Create `demo/` at the repository root with its own `package.json` and committed npm lockfile. Use npm scripts for development, build, and the small client checks. The Python image and `uv.lock` do not consume this directory. This is simpler than embedding assets in FastAPI or adding a second runtime service. A later change may serve the built static files through the existing VPS Nginx.

### One page with offline states

Render the Math Tutor technical page directly without a routing library. A small fixture selector available in local development demonstrates idle, pending, result, and failure states. A production build remains clearly labeled as a technical demo and does not imply that a live model call exists. The result preview is marked sample data; unknown usage is shown as unknown. Do not invent a learner conversation or equation workflow in this slice.

### No browser secret and no live proxy yet

No live request is needed to verify this first slice. Keep any future API path in a same-origin relative URL and avoid configurable remote API origins, `VITE_*` secrets, or browser `X-API-Key` handling. `feature-035` defines the production gateway and its route; `feature-036` adds the bounded smoke call. This avoids shipping a development proxy as a production access control.

### CI check without provider or API credentials

Add a frontend check to the existing CI workflow that installs from the committed lockfile and runs the client checks and build. It receives no repository secrets, API key, or provider credential. Keep the existing Python CI checks intact. Use a small test focused on the page's state and sample-data labeling; the production build is the main reproducibility check.

## Risks / Trade-offs

- [A fixture result could be mistaken for a model result] → Label fixture output as sample and make the lack of live model access visible.
- [Frontend dependencies add maintenance] → Keep the dependency set narrow and commit the lockfile; pin CI action versions according to repository practice.
- [A later gateway may choose a different public path] → Avoid hardcoded absolute API origins and decide the mounted URL in `feature-035`.

## Migration Plan

This change adds a client module and CI check only. It has no production migration or release. Rollback removes the client and CI step without touching the Python service. The hosted release and rollback design belong to `feature-035`.
