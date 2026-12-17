# Design

## Context

See `proposal.md` for motivation and the `production-deployment` delta for the new production state. `ops-009` left production on `ai-researcher:0.1.0`, while `compose.prod.yml` and `ops/deploy.sh` passed a disposable core gate. The first published GHCR image was audited but has the old migration-on-start entrypoint; the candidate for cutover must be a later image built after `ops-009` merged. The VPS is shared, has limited free disk, and keeps application secrets in its local `.env`.

## Goals / Non-Goals

**Goals:** Execute one operator-driven, same-schema digest cutover and retain enough identity, timing and state evidence to review the result. Confirm the production API through Nginx and TLS after the switch.

**Non-Goals:** Intentionally induce a production failure, run a rollback drill, add SSH credentials to GitHub, or claim a manual push-to-smoke interval represents future automatic deployment latency.

## Decisions

### D1: Select the post-merge image by verified commit and top-level digest

Use a successful `CI` push run and its corresponding successful `Publish image` run for the same full `master` SHA. Check the SHA tag, OCI revision/source labels, `linux/amd64` child and top-level manifest digest. Select the top-level digest reported by publication, not the previously audited old-entrypoint image or a mutable tag. A missing or mismatched link stops the release. A tag-only release was considered and rejected because it cannot identify immutable production bits.

### D2: Gate the first cutover on schema and recoverability

Before the switch, refresh VPS disk space, current container image ID, release state, current database revision and candidate Alembic head. Confirm the source-built image and candidate use the same schema; if they do not, require prior proof on Neon `dev` that the old image serves with the resulting schema and a documented data recovery path before proceeding. No migration or database downgrade is improvised during the live cutover. Keep the prior image and configuration available, and do not alter the shared host's SSH/firewall policy. Skipping the preflight was considered and rejected because the first transition crosses image formats.

### D3: Use the existing guarded script for the normal path

Update `/opt/ai-researcher` to the verified `master`, then invoke `ops/deploy.sh` with the selected digest. It already holds the server lock, checks disk, measures pull, runs any allowed migration, switches Compose without a build, waits for readiness, checks external HTTPS, and records release state. Do not add a one-off production command that bypasses these gates. If an actual failure occurs, follow the script's existing conditional rollback and recovery behavior; do not intentionally cause one for this change.

### D4: Record a factual first-release baseline

Capture the GitHub build, registry push and publication-job durations that are available; mark inaccessible summary fields unavailable. On the VPS, record pull seconds and cached/downloaded status from `.deploy/deploy-log.jsonl`, the previous and current image IDs, final digest, Alembic revision, smoke result and approximate verification time. Record CI creation and smoke completion timestamps separately if available, identifying operator wait as part of the manual interval. Check the running container image and external `/health/ready` against the script's success record. Store no `.env` contents or API key in the evidence.

## Risks / Trade-offs

- **Live cutover briefly interrupts traffic** → Run at an agreed operator window and use the bounded smoke gate; the previous image remains available.
- **The candidate introduces a migration** → Stop for dev-first compatibility evidence and the existing recovery procedure before touching production.
- **GHCR, disk or HTTPS fails during release** → Treat the script's non-zero result as a failed release, inspect its state and logs, and use only its compatibility-gated recovery path.
- **First pull may be cached** → Report the observed cached/downloaded classification and avoid presenting the value as an uncached network baseline.

## Migration Plan

1. Verify the selected post-merge image, CI linkage and digest; capture build/push timing evidence.
2. Before any service change, inspect VPS checkout, disk, current image, release state and schema compatibility.
3. Run the existing digest deploy once and wait for its bounded release smoke check.
4. Verify the running digest and public API; record timing and state evidence in `tasks.md` and the runbook.
5. If the run fails, stop this happy-path change and follow the existing recovery procedure. A deliberate rollback drill belongs to later verification work.
