# Design

## Context

The application already validates TMDB and LLM settings and the public Movie Research routes exist. Both Compose files currently pass only `DATABASE_URL`, `API_KEY`, `APP_ENV`, and `LOG_LEVEL`; Compose's project `.env` supplies interpolation values but is not automatically copied into the container. `ops/deploy.sh` deploys a digest and treats a repeat of the current digest as a verification-only operation. Nginx's `proxy_read_timeout` is 30 seconds; Movie Q&A can run for up to 45 seconds. The broader Platform MVP 0.2 `POST /run` 60/90/100-second proposal is separate from this Movie Q&A route.

## Goals / Non-Goals

**Goals:** Make both existing providers configurable in production with server-only credentials and disabled defaults; make the Q&A timeout chain viable; verify the wiring without real secrets in CI; document safe operator activation and recovery.

**Non-Goals:** Change provider adapters, Q&A response bodies, the 45-second application budget, the release image identity rules, or the later Platform `POST /run` contract.

## Decisions

1. **Explicit Compose environment mapping.** Add each existing `LLM_*` and `TMDB_*` setting to both Compose files with documented defaults for non-secret fields and empty defaults for provider secrets. Do not use blanket `env_file:` injection: it would pass unrelated variables such as test database settings. Keep `LLM_ENABLED` and `TMDB_ENABLED` false unless the operator explicitly enables them. Do not make provider keys Compose-required because disabled deployments must still start.
2. **Server-only credential source.** The operator edits `/opt/ai-researcher/.env` (mode `600`) on the VPS. GitHub CI, the release workflow, the Docker image, and tracked configuration contain no real provider values. Verification captures `docker compose config` only with fake values and never prints production Compose expansion, which would expose interpolated secrets. A production check inspects presence without emitting values.
3. **Q&A deadline chain.** Retain the application's 45-second total budget and 10/5-second per-call clamps. Give the Q&A path a 90-second Nginx read timeout and document a client deadline of at least 100 seconds; retain the shorter proxy timeout for other paths if the Nginx location layout allows it. Raise Docker stop grace to 60 seconds so an in-flight Q&A request can finish during a container replacement. No unlimited timeout is introduced. These 90/100 numbers also align with the proposed Platform timeout chain without changing its separate 60-second application budget.
4. **Environment-only reconfiguration.** A repeat `ops/deploy.sh` of the current digest is verification-only and cannot apply edited `.env` values. The runbook must require a locked, explicit Compose force-recreate of the current digest, followed by readiness and HTTPS checks, or an ordinary release to a new digest. Keep a mode-`600` backup of the prior server environment file until verification passes; restore it and recreate the previous configuration on failure. This operation must not alter the digest release record or run a migration. The existing lock and image-state checks must be respected before any manual recreate.
5. **Verification with fake values first.** Add focused Compose contract checks for both files: flags default off, all declared provider settings reach the service, invalid/missing enabled secrets fail safely through application validation, and no secret appears in image or tracked output. Run lint, offline tests and Nginx syntax checks in a disposable environment. Only after a verified release may the operator perform one budgeted HTTPS TMDB search and Q&A request with real credentials; record redacted results and the running digest.

## Risks / Trade-offs

- **Secret exposure through diagnostic commands** → Never print production `docker compose config`, `docker inspect` environment, or `.env`; test with fake values and redact live evidence.
- **A forced recreation can interrupt active requests** → Use the release lock, bounded readiness/smoke checks and the 60-second stop grace; schedule activation when traffic is low.
- **Production egress may block TMDB or polza.ai** → Test TLS reachability from the VPS without printing tokens. If polza.ai requires the existing SOCKS tunnel, document and verify a server-side route before enabling Q&A; do not silently change the configured HTTPS origin.
- **Credentials or live budget may be unavailable** → Complete offline wiring verification, leave the live activation task open, and do not claim the VPS providers are operational.

## Migration Plan

1. Verify the prior production digest, host disk/memory, and a restorable copy of the current server environment file. Apply and test the tracked Compose/Nginx/runbook changes through the normal CI/release path with both providers still disabled.
2. Operator installs TMDB and LLM credentials and enables the intended flags in `/opt/ai-researcher/.env`, then performs the documented locked recreation of the current digest. Verify readiness, Research/health regression, one budgeted TMDB title search, and one budgeted Q&A call through HTTPS.
3. On failure, restore the previous environment file and recreate the same digest, then verify the prior behavior. For an image failure, use the existing guarded digest rollback path; never copy provider credentials into GitHub or the image.
