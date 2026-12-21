# Proposal

## Why

The verified production release now runs the Movie Research Q&A application and the updated
Compose configuration. Provider access is still disabled, the tracked Nginx site is not yet
installed on the VPS, and the live endpoint checks recorded as `manual-010` remain pending.
This is the operations step that completes the provider activation approved in `ops-004`.

## What Changes

- Apply the tracked Nginx site from the deployed checkout on the VPS, verify it with `nginx -t`
  and reload Nginx so `/api/v1/movie-research/query` gets its finite 90-second read timeout.
- Enable the configured LLM and TMDB providers in the server-only environment through the
  documented locked, environment-only recreation of the current digest, with a mode-600 backup
  for rollback and no credential printed.
- Verify the running digest, disk and memory, outbound provider access, and the HTTPS Movie
  Research endpoints: a title search and one bounded Q&A request with a client timeout of at
  least 100 seconds and the approved paid-call budget.
- Record the redacted date, digest, statuses and result in `manual-010-live-production-activation`
  and this change; keep the public activation note general.

Out of scope: application, API, schema, dependency or deployment-code changes; paid calls in
CI; additional provider credentials; UI work; the separate Platform MVP 0.2 release.

**Layers:** `deploy`, `docs`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. This change verifies and activates the existing `production-deployment` behavior and sets
`skip_specs: true`.

## Impact

- Runtime: VPS Nginx site install/reload and provider flags in `/opt/ai-researcher/.env`, with
  the same running image digest (no rebuild, no migration).
- Repository: `docs/manual-testing-backlog.md`, `openspec/backlog.md` and this change's records
  only. No secrets or server-specific values are committed.
