# Tasks

## 1. Preflight and Nginx

- [x] 1.1 Verify the running production digest matches the recorded release, no release is in progress, disk and memory are adequate, outbound TMDB/LLM access works from the VPS, and the installed Nginx site differs from the tracked file before the change. Verify each assertion with read-only checks and record the digest.
- [x] 1.2 Install the tracked Nginx site from the deployed checkout on the VPS, run `sudo nginx -t` and reload, then confirm the installed file matches the tracked file and the Q&A location carries `proxy_read_timeout 90s` while other routes keep finite limits. Verify the reload succeeds and the exact location expires is present.

## 2. Provider activation and endpoint verification

- [x] 2.1 Under the release lock, back up `/opt/ai-researcher/.env` to `.deploy/provider-env-backup` at mode 600, set `LLM_ENABLED=true` and `TMDB_ENABLED=true` without printing any value, check the Compose config quietly, and recreate only `api` on the recorded digest with `--no-build --force-recreate`. Verify `/health/ready` returns 200/connected, the container image equals the recorded image ID, and the release smoke passes.
- [x] 2.2 Over HTTPS, run one title search for `{"title":"The Matrix","year":1999}` and one bounded Q&A request with a client timeout of at least 100 seconds. Verify the title search answers `200` with `movie_id` 603 first, the Q&A answers `200` within the 45-second application budget with a grounded answer and `sources` built only from movies the executed tools returned, and neither the response nor the Nginx/container logs contain provider credentials; redact the evidence before recording it.
- [x] 2.3 Confirm the documented rollback path is ready before recording success: the mode-600 environment backup exists and a failure during activation would restore it and recreate the same digest. Verify the backup presence/permissions and record the rollback check; do not perform a failure drill on production.

## 3. Evidence and archive

- [x] 3.1 Update `manual-010-live-production-activation` to its outcome with date, running digest, HTTP statuses, latency and redacted answer/source summary, keep the note otherwise general, record the Verification table in this file, and run `openspec validate ops-016-production-provider-activation --strict`.
- [x] 3.2 Archive the change, mark `ops-016-production-provider-activation` `Done` in `openspec/backlog.md`, and verify `openspec validate --archived`.

## Verification

Date: 2026-12-21. Running production digest:
`ghcr.io/abr-ya/ai-researcher-py@sha256:9c67f09ae84066bbcf60d03f5a64e905c46170ec74f897879c5928cefe2b8fee`.

| Check | Result |
|---|---|
| 1.1 preflight | `/opt/ai-researcher` at `83909dc`; release state `in_progress: null`; recorded image ID equals the running `ai-researcher-api-1` image ID; 4 GB disk available, 513 MiB memory available; VPS egress TMDB `401` in 0.17 s (expected without a token), `polza.ai` `200` in 0.59 s; installed Nginx site differed from the tracked file before the change; `/health/ready` `200` |
| 1.2 Nginx | Installed `ops/nginx/ai-researcher.conf` on the VPS, `sudo nginx -t` successful, reload succeeded; installed file byte-identical to the tracked file; exact `/api/v1/movie-research/query` location has `proxy_read_timeout 90s`, other routes keep `30s` |
| 2.1 provider activation | Under the release lock: `.deploy/provider-env-backup` and `.env` both mode `600`; enabled required provider flags without printing values; `docker compose ... config --quiet` clean; `--no-build --force-recreate api` on the recorded digest; running image ID matches the recorded image ID; container `healthy`, `/health/ready` `200`; release smoke at `2026-12-21T04:39:46Z` passed **12/12** |
| 2.2 HTTPS endpoints | `POST /api/v1/movie-research` `{"title":"The Matrix","year":1999}` → `200` in 0.50 s, 3 candidates, first `movie_id` 603 «The Matrix» (1999-03-31). `POST /api/v1/movie-research/query` with `Кто режиссёр фильма The Matrix (1999) и о чём этот фильм?`, client timeout 100 s → `200` in 5.48 s, Russian grounded answer naming Лана Вачовски и Лилли Вачовски with plot/genres/runtime/rating, four `sources`: `search_movies` 603, 684431, 684428 and `get_movie_details` 603. Responses, container log and Nginx access log contained none of the credentials |
| 2.3 rollback readiness | `.deploy/provider-env-backup` present at mode `600`; runbook restore-and-recreate commands verified against the lock/digest state; no failure drill was run on production |
| 3.1 records and validation | `docs/manual-testing-backlog.md` `manual-010-live-production-activation` → `Passed`; `openspec validate ops-016-production-provider-activation --strict` — valid |
| 3.2 archive | `openspec archive ops-016-production-provider-activation --yes`; backlog row `ops-016-production-provider-activation` → `Done`; `openspec validate --archived` and `openspec validate --specs --strict` recorded after archive |
