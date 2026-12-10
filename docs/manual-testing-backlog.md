# Manual Testing Backlog

Checks that cannot run inside the automated suite because they need an environment the
repository cannot provide on its own: a real PostgreSQL server, a Docker installation or
credentials that only the maintainer holds.

A check enters this list when the change that motivated it defers it. The change keeps
its own tasks complete and the check leaves the change — it does not stay behind as an
open task in a change that is about to be archived. Update the status after the check has
been performed and keep the row instead of deleting it.

| ID | Change | Check | Expected result | Status |
|---|---|---|---|---|
| `manual-001-readiness-against-postgresql` | `feature-002-app-foundation` | Start the service with `DATABASE_URL` pointing at a running PostgreSQL — the Neon connection string with `?sslmode=require`, or the local container of the test suite — and call `curl -s http://127.0.0.1:8000/health/ready` | `200` with `{"status":"ready","database":"connected"}` | `Passed` on 2026-12-10 |
| `manual-002-migration-against-postgresql` | `feature-003-database-layer` | Run `uv run alembic upgrade head` against the Neon database and inspect the `research` table and the revision it reports | The table carries the six columns of `docs/MVP_0.1.md` §6, the primary key and both non-empty checks, and `uv run alembic current` reports the head revision | `Passed` on 2026-12-10 |

## Notes

- `manual-001` closed on 2026-12-10 against the Neon database: `GET /health/ready`
  answered `200` with `{"status":"ready","database":"connected"}` on a running server. The
  automated suite covers the same route with a stubbed probe, so it needs no credentials.
- The readiness endpoint answers `503` with `{"status":"not_ready","database":"unavailable"}`
  when the database cannot be reached and `{"status":"not_ready","database":"not_configured"}`
  when no connection string is set. Both paths are covered by the automated suite.
