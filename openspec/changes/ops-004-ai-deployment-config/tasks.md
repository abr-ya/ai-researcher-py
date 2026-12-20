# Tasks

## 1. Provider settings in both deployment modes

- [x] 1.1 Add explicit `LLM_*` and `TMDB_*` environment mappings to `compose.prod.yml` and `docker-compose.yml`, keeping both flags false and keys empty by default. Verify with fake values and `docker compose config --format json` that each setting reaches `api.environment` in both files and that absent values keep providers disabled.
- [x] 1.2 Add focused offline checks for the Compose settings and safe application validation, including a missing enabled key and an unchanged no-provider startup. Verify the checks pass without real provider credentials, network calls, or production secrets in test output.

## 2. Q&A proxy and shutdown limits

- [ ] 2.1 Update the Nginx Q&A location and both Compose stop grace periods for the 45-second application budget, retaining finite deadlines for other routes. Verify the configured limits with focused tests and `nginx -t` in a disposable environment.
- [ ] 2.2 Document the 45/90/100-second application/proxy/client chain and the 60-second stop grace in `docs/ci-cd/deployment.md`, distinguishing the separate Platform `POST /run` plan. Verify the documented values match tracked configuration and the current Movie Q&A spec.

## 3. Safe activation and integration evidence

- [ ] 3.1 Document server-only credential installation, mode-600 backup, a locked environment-only recreation of the current digest (because `ops/deploy.sh` is idempotent for that digest), verification, emergency disable and recovery in `docs/ci-cd/deployment.md`. Verify the commands against the guarded release state and with fake values on disposable infrastructure; no production secret may be printed.
- [ ] 3.2 Run `openspec validate ops-004-ai-deployment-config --strict`, Ruff, the full isolated PostgreSQL suite, and focused Compose/Nginx checks. Record commands and results below, including unchanged Research/health/title-search contracts.
- [ ] 3.3 With operator-provided VPS credentials and an approved paid-call budget, verify the running digest, memory/disk, outbound TMDB and LLM access, HTTPS TMDB title search, and one bounded Movie Q&A call. Record date, digest and redacted results below. If access or budget is unavailable, keep this task open and do not claim production activation.

## Verification record

Pending implementation and operator activation.

## Workflow follow-up

- Obtain per-stage commit approvals before committing implementation.
- Archive and mark the backlog row `Done` only after all tracked tasks and verification records are complete.
