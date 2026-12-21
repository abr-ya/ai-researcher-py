# Proposal

## Why

Movie Research title search and Q&A are implemented, but both production Compose files pass only database and API-key settings to the container. Values placed in the VPS `.env` for TMDB and the LLM therefore do not reach the application, and the proxy's 30-second read timeout is shorter than the Q&A execution budget. One deployment change should make both providers operable without putting credentials in Git, CI, or the image.

## What Changes

- Pass the existing TMDB and LLM settings explicitly from the VPS environment file into the production and emergency Compose services, with both providers disabled by default and no new application settings.
- Keep `TMDB_READ_ACCESS_TOKEN` and `LLM_API_KEY` on the VPS only; document operator activation, safe validation, emergency disable and recovery without printing values.
- Align the Q&A timeout chain with the existing 45-second execution budget: retain bounded model and TMDB calls, give the proxy and client longer limits, and allow graceful container shutdown to cover an in-flight Q&A request.
- Verify Compose interpolation and container configuration with fake credentials, keep CI secret-free, and document an operator-controlled HTTPS smoke with real development/production credentials and an approved budget. Check VPS memory/disk before enabling paid calls.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `production-deployment`: provider secrets stay on the VPS, the Compose services pass their settings to the container without exposing them, and Q&A has a viable proxy/shutdown timeout chain and an emergency off switch.

## Impact

- **Layers:** `deploy`, `docs`, and deployment-contract tests; no API, database or authentication behavior change.
- **Files:** `compose.prod.yml`, `docker-compose.yml`, `ops/nginx/ai-researcher.conf`, `docs/ci-cd/deployment.md`, and focused tests; `.env.example` already declares the settings.
- **Operations:** the operator supplies real provider credentials only in `/opt/ai-researcher/.env` (mode `600`) and activates them through the guarded release/recreate path. The current digest release flow, Neon database and loopback-only application port remain in place.
- **Out of scope:** creating or storing real credentials in the repository or GitHub, changing the model or TMDB adapters, broadening the public API, a new paid request in CI, schema migrations, and the separate Platform MVP 0.2 release milestone `ops-005`.
