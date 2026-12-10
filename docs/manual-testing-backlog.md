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
| `manual-001-readiness-against-postgresql` | `feature-002-app-foundation` | Start the service with `DATABASE_URL` pointing at a running PostgreSQL — the Neon connection string with `?sslmode=require`, or the local container of the test suite — and call `curl -s http://127.0.0.1:8000/health/ready` | `200` with `{"status":"ready","database":"connected"}` | `Pending` |

## Notes

- `manual-001` closes when the readiness endpoint answers `200` against a real server.
  The automated suite covers the same route with a stubbed probe, because neither Neon
  credentials nor the local PostgreSQL container exist on the development machine yet.
- The readiness endpoint answers `503` with `{"status":"not_ready","database":"unavailable"}`
  when the database cannot be reached and `{"status":"not_ready","database":"not_configured"}`
  when no connection string is set. Both paths are covered by the automated suite.
