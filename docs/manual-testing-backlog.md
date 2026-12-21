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
| `manual-003-test-database-container` | `feature-007-cross-cutting-test-suite` | On a machine with Docker, run `docker compose -f docker/compose.test.yml up -d`, export `TEST_DATABASE_URL='postgresql+psycopg://research:research@127.0.0.1:5433/research_test'`, run `uv run pytest`, then `docker compose -f docker/compose.test.yml down` | The health check turns healthy, the whole suite is green against the container, and `down` leaves no data behind | `Passed` on 2026-12-12 — Docker 29.1.3 and Compose 2.40.3 on Linux Mint 21.3; `postgres:17-alpine` turned healthy, `149 passed`, and `down` removed the container, its network and freed port 5433 |
| `manual-004-ci-first-run` | `feature-009-ci-github-actions` | Push the change (or merge it) and open the run of the `CI` workflow for that commit in GitHub Actions; then open a pull request against `master` and check its run | The `Checks` job is green on `master`, the pull request reports the same check, the PostgreSQL service step starts before the tests, and the run needs no repository secret | `Passed` on 2026-12-12 — the pull request run finished green in 32 s (`49004171799`) and the `master` run after the merge in 27 s (`49004341109`); the badge reports `passing`, and neither run used a repository secret |
| `manual-005-vps-certificate-and-renewal` | `ops-001-vps-deployment` | After the VPS deployment: `openssl s_client -connect 31.187.73.201.sslip.io:443 -servername 31.187.73.201.sslip.io </dev/null \| openssl x509 -noout -issuer -subject -dates`, then `sudo certbot renew --dry-run` on the server | The issuer is Let's Encrypt, the subject carries the sslip.io name, both dates are in the future, and the dry run succeeds with the stop/start hooks | `Passed` on 2026-12-13 — issuer `O = Let's Encrypt, CN = YE2`, subject `CN = 31.187.73.201.sslip.io`, valid 2026-12-13 to 2027-03-13, and `certbot renew --dry-run` succeeded with the stop/start hooks |
| `manual-006-tracked-nginx-config` | `ops-001-vps-deployment` | On the deployed host, once the certificate exists: `sudo nginx -t` with the tracked file installed in `sites-available`, and `cmp` against the checkout | Nginx accepts the configuration and the file on the server is byte-identical to `ops/nginx/ai-researcher.conf` | `Passed` on 2026-12-13 — nginx restarted with the tracked file (`nginx -t` clean), `cmp` reported no difference, and the proxy answers on 80 and 443 |
| `manual-007-bounded-statement-on-production` | `debt-001-bounded-database-calls` | On the deployed service, from the container: open a transaction through the request engine (`docker compose exec api python -c "..."`), run `SELECT pg_sleep(6)` and time it; then call `GET /api/v1/research` | The slow statement is cancelled by the server within the 5 s statement bound and fails with `OperationalError` (SQLSTATE `57014`); no request hangs beyond the bound, and the next API request answers `200` | `Pending` |
| `manual-008-deploy-check-core-ops-011` | `ops-011-auto-deployment` | **High priority.** On a Linux machine with Docker (not the shared production VPS), from the checkout run `ops/tests/deploy-check.sh --core` and capture its final PASS/FAIL summary | The short disposable matrix exits 0 with no FAIL lines, confirming the manual `ops/deploy.sh` digest release path, lock, migration compatibility, smoke and rollback behavior still work after the automatic-path changes | `Passed` on 2026-12-19 during `ops-013` — Linux Docker 29.1.3, Compose 2.40.3; exit 0, `passed=20 failed=0`; disposable containers removed |
| `manual-009-live-qa-slice` | `feature-025-movie-research-qa-api` | **High priority — gates the Q&A release and the start of the v0.2 demo UI.** On a host that reaches `https://polza.ai/api/v1` and TMDB (the build host through the SOCKS tunnel on the VPS, keys staying local), with approved development credentials and budget, start the service with the LLM and movie data enabled and send one bounded live question to `POST /api/v1/movie-research/query`; capture SHA, date, base URL and redacted evidence (answer, sources, no error leak) | `200` with a grounded answer in the language of the question and `sources` built only from movies the executed tools returned, within the budgets (4 generations, 3 tool calls, 45 s) — one live model + TMDB round, never recorded without a run | `Passed` on 2026-12-20 — SHA `927e978` (code `b2bec97`), local service `http://127.0.0.1:8000` with `polza.ai` reached through the SOCKS tunnel on the VPS and keys staying local. One question `Кто режиссёр фильма The Matrix (1999) и о чём этот фильм?` answered `200` in 17.52 s with a Russian grounded answer naming Лана Вачовски и Лилли Вачовски and the plot; `sources` had four entries built from executed tools only — `search_movies`: 603 `The Matrix` (1999-03-31), 684431 `Making "The Matrix"`, 684428 `The Matrix: What Is Bullet-Time?`, and `get_movie_details`: 603 `The Matrix`. No key or token appeared in the response or server log; tunnel and server stopped. TMDB and the model slice were covered by this run |
| `manual-010-live-production-activation` | `ops-016-production-provider-activation` | **High priority — gates declaring production Q&A active.** After the verified release is deployed: apply the documented production configuration and complete the provider activation steps in `docs/ci-cd/deployment.md`, then verify over HTTPS: `POST /api/v1/movie-research` with `{"title":"The Matrix","year":1999}` and one bounded `POST /api/v1/movie-research/query` with a client timeout of at least 100 s; record date, digest and redacted results | Running digest matches the release record; outbound provider access works from the VPS; title search answers `200` with `movie_id` 603 first; one Q&A call answers `200` within 45 s with a grounded answer and `sources` built only from movies the executed tools returned; no credential appears in the response or logs; documented rollback works on failure | `Pending` — deferred from `ops-004`; next task is proposed `ops-016-production-provider-activation` |

## Notes

- `manual-001` closed on 2026-12-10 against the Neon database: `GET /health/ready`
  answered `200` with `{"status":"ready","database":"connected"}` on a running server. The
  automated suite covers the same route with a stubbed probe, so it needs no credentials.
- The readiness endpoint answers `503` with `{"status":"not_ready","database":"unavailable"}`
  when the database cannot be reached and `{"status":"not_ready","database":"not_configured"}`
  when no connection string is set. Both paths are covered by the automated suite.
- `manual-008` was deferred from `ops-011-auto-deployment` because the implementation
  workstation had no Linux/Docker runtime. It passed on a non-production Linux host during
  `ops-013`; the core gate is not run on the shared production VPS.
- `manual-009` was deferred from `feature-025-movie-research-qa-api` because the live slice
  needed the SOCKS-tunneled network path to `polza.ai` that only the VPS provides. The offline
  suites prove the loop, budgets and grounding with fakes, and the TMDB half passed live on
  2026-12-20 (one `200` title-search round, ~1 s). The remaining model half passed live on
  2026-12-20 through the same tunnel: one bounded `POST /api/v1/movie-research/query` answered
  `200` in 17.52 s with a grounded Russian answer and four `sources` built only from movies
  returned by `search_movies` and `get_movie_details`; the Q&A release gate and the v0.2
  demo UI gate are cleared.
- `manual-010` was deferred from `ops-004-ai-deployment-config`; the production activation and
  HTTPS endpoint checks follow as the next proposed task,
  `ops-016-production-provider-activation` in `openspec/backlog.md`.
