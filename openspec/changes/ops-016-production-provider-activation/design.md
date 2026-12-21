# Design

## Context

`ops-004` merged and the automatic release deployed `master` `83909dc` to the VPS: the running
container matches the recorded digest and is healthy, while the production Compose now passes
the provider settings from `/opt/ai-researcher/.env`. Provider credentials were staged on the
server with both enable flags unset; the tracked Nginx site on the server predates the Q&A
location. Provider activation and the live endpoint checks are the approved remaining work.

## Goals / Non-Goals

**Goals:** Complete the documented production activation on the already deployed digest and
verify the HTTPS endpoints with redacted evidence, without changing application code, schema,
image or public contracts.

**Non-Goals:** A new release, migrations, provider/model/table changes, broader API or UI work,
fault injection on production, or committing any credential.

## Decisions

1. **Use the tracked runbook exactly.** Follow `docs/ci-cd/deployment.md` § Movie Research
   provider activation. Install `ops/nginx/ai-researcher.conf` from the deployed checkout with
   `sudo cp`, verify with `sudo nginx -t`, reload, and confirm the installed file matches the
   tracked one and the exact Q&A location carries `proxy_read_timeout 90s` (other routes keep
   `30s`).
2. **Never print or log provider values.** Read the server environment only to back it up to
   `.deploy/provider-env-backup` at mode 600 and to set the two enable flags; never echo the
   file, expanded Compose config or container environment. All commands run through SSH with
   values read inside a locked remote script, not in command arguments or output.
3. **Activate on the current verified digest.** Take `IMAGE_DIGEST` from
   `.deploy/release-state.json` after asserting no release is in progress and the container
   image matches the recorded image ID. Recreate only `api` with `--no-build --force-recreate`
   under the release lock; no image change or migration. Verify the container returns healthy
   and the release smoke passes.
4. **Live endpoint evidence stays redacted.** From the VPS (or against its public HTTPS name),
   send one authenticated HTTPS title search `{"title":"The Matrix","year":1999}` and one
   bounded Q&A question with a client timeout of at least 100 seconds. Record the date, running
   digest, HTTP statuses, latency, answer/source facts and the absence of credentials in the
   response and Nginx/container logs; do not paste prompts or raw upstream payloads into the
   repository.
5. **Rollback is ready before activation.** If activation or a check fails, restore
   `.deploy/provider-env-backup` to `.env` (mode 600), recreate the same digest under the same
   lock and rerun the release smoke; leave the change unarchived until the activation outcome is
   recorded honestly.
6. **Public notes remain general.** Update `manual-010` with the outcome (date, digest and
   redacted evidence) without describing credential locations/staging or other operational
   details beyond the tracked runbook.

## Risks / Trade-offs

- **Brief restart during recreation** → same digest, no build/migration, 60-second stop grace;
  run under the lock with smoke verification afterwards.
- **Provider failure or budget edge on the live Q&A call** → the bounded client timeout and
  documented rollback restore the disabled provider state; record the failure instead of
  claiming success.
- **Nginx reload issue** → `nginx -t` runs before reload and the prior site file can be kept in
  the deployed checkout for restore.
- **Accidental secret disclosure** → no values in arguments/output; verify redaction checks
  before recording evidence.

## Migration Plan

No schema or application migration. Runtime flags change from disabled to enabled on the
already-deployed digest; rollback restores the backup environment and recreates the same image.
