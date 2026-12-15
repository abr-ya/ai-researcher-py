# Proposal

## Why

Today one Neon database serves both development and production: local runs and manual
experiments hit the same database that answers the public endpoint, and the development
and production connection strings are the same credential. MVP 0.2 brings paid LLM calls
and new migrations (`research_runs`), and its stage plan
(`docs/MVP_0.2_BACKLOG.md` §0.2.1, `ops-003`) requires the environments separated before
that integration starts, so a migration or a careless local write can never reach the
database behind the public API.

## What Changes

- A development database is created as a **branch inside the existing Neon project**
  (copy-on-write, one console). Production stays on the project's main branch.
- The dev branch's role password is **reset**, so the development and production
  credentials no longer coincide; each connection string works only against its own
  endpoint.
- The local `.env` (development) carries the dev branch connection string only; the
  production connection string stays on the VPS, as today.
- The release procedure gains an explicit rule: **migrations are applied to the
  development database first and verified there**, then applied to production during the
  release.
- Documentation is updated: the deployment runbook documents the two databases and the
  dev-first migration rule; the AGENTS.md note about the development database is
  corrected; `.env.example` gains a comment clarifying that a local `DATABASE_URL` points
  at the development branch.
- The deployment's firewall/SSH posture is re-checked once against the
  `production-deployment` requirements, and the finding is **recorded on the
  `debt-003-shared-host-ssh-hardening` backlog row** — `debt-003` itself stays open and
  out of scope.

### Out of scope

- Any application code change — no route, schema, setting or dependency changes;
  `DATABASE_URL` remains the only database setting and the test suite is untouched.
- The test database (`docker/compose.test.yml`) — already isolated, stays as is.
- Moving the development database to a separate Neon project — recorded as a fallback in
  the design, executed only if data sensitivity or isolation needs grow.
- Closing or implementing `debt-003-shared-host-ssh-hardening`.
- Anything of MVP 0.2 beyond this preparation: no LLM provider code, no `research_runs`.

## Capabilities

### New Capabilities

- `database-environments`: which long-lived databases the project keeps (development,
  production), how they are isolated from each other, whose credentials open which one,
  and the order in which migrations reach them.

### Modified Capabilities

<!-- None: no existing requirement changes. `database-access` ("the configured connection
string selects the database"), `test-environment`, `application-configuration` and
`production-deployment` keep their current wording; this change adds the missing
environment-split capability beside them. -->

## Impact

- **Layer:** db, deploy, docs.
- **Neon project (operator actions):** one new branch, one password reset — no new
  project, no plan change, no cost (free tier).
- **Files:** `.env.example` (comment), `docs/ci-cd/deployment.md` (environment and
  migration-order sections), `AGENTS.md` (development-database note),
  `openspec/backlog.md` (debt-003 finding note). No code, no CI workflow, no migrations
  are touched.
- **Risk:** low and reversible — a branch is deleted as easily as it is created, and
  production is untouched throughout.
