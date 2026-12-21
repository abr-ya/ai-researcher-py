# Tasks

## 1. Preflight and Nginx

- [ ] 1.1 Verify the running production digest matches the recorded release, no release is in progress, disk and memory are adequate, outbound TMDB/LLM access works from the VPS, and the installed Nginx site differs from the tracked file before the change. Verify each assertion with read-only checks and record the digest.
- [ ] 1.2 Install the tracked Nginx site from the deployed checkout on the VPS, run `sudo nginx -t` and reload, then confirm the installed file matches the tracked file and the Q&A location carries `proxy_read_timeout 90s` while other routes keep finite limits. Verify the reload succeeds and the exact location expires is present.

## 2. Provider activation and endpoint verification

- [ ] 2.1 Under the release lock, back up `/opt/ai-researcher/.env` to `.deploy/provider-env-backup` at mode 600, set `LLM_ENABLED=true` and `TMDB_ENABLED=true` without printing any value, check the Compose config quietly, and recreate only `api` on the recorded digest with `--no-build --force-recreate`. Verify `/health/ready` returns 200/connected, the container image equals the recorded image ID, and the release smoke passes.
- [ ] 2.2 Over HTTPS, run one title search for `{"title":"The Matrix","year":1999}` and one bounded Q&A request with a client timeout of at least 100 seconds. Verify the title search answers `200` with `movie_id` 603 first, the Q&A answers `200` within the 45-second application budget with a grounded answer and `sources` built only from movies the executed tools returned, and neither the response nor the Nginx/container logs contain provider credentials; redact the evidence before recording it.
- [ ] 2.3 Confirm the documented rollback path is ready before recording success: the mode-600 environment backup exists and a failure during activation would restore it and recreate the same digest. Verify the backup presence/permissions and record the rollback check; do not perform a failure drill on production.

## 3. Evidence and archive

- [ ] 3.1 Update `manual-010-live-production-activation` to its outcome with date, running digest, HTTP statuses, latency and redacted answer/source summary, keep the note otherwise general, record the Verification table in this file, and run `openspec validate ops-016-production-provider-activation --strict`.
- [ ] 3.2 Archive the change, mark `ops-016-production-provider-activation` `Done` in `openspec/backlog.md`, and verify `openspec validate --archived`.
