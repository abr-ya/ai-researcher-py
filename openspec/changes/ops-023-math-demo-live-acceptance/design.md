# Design

## Context

See `proposal.md`. `feature-036-math-demo-model-record` is merged and archived; its
offline implementation already provides `GET`/`POST /api/demo/v1/model-smoke`, the additive
`demo_model_interactions` migration `20261226_0001`, durable per-tester/global lifetime
admission, owner-filtered history, safe usage handling and the matching client UI. The
production deployment currently runs an earlier API and demo revision; the smoke feature
flag defaults to `false`, and migration `20261226_0001` is not yet on production. Manual
API releases and the manual/reusable React demo release update the host, but selective
release-state artifacts must be refreshed after manual releases (runbook §7a and
`react-demo-release.md` §7). `ops-022` separately owns selective-release live acceptance.

## Goals / Non-Goals

**Goals:**

- Prove the additive migration is compatible on Neon `dev` with both candidate and previous
  production API images before touching production.
- Release the API and demo safely with the paid action disabled, then enable a small,
  bounded two-attempt trial and prove TUI-006 end-to-end with two testers over HTTPS.
- Prove quota, ownership isolation, revocation, flag-off, demo/API rollback/restore and
  aggregate monitoring, then refresh release-state artifacts and close TUI-006 with redacted
  evidence.

**Non-Goals:**

- No new API/database/client code, no API contract change, no provider/model change and no
  new migration.
- No learner prompts, Math Tutor tutoring/product acceptance, public enrollment, host-wide
  hardening, new authentication channel or selective-release live acceptance (`ops-022`).
- No unbudgeted retries, raised limits without a new budget decision, schema downgrade or
  automatic rollback of data.

## Decisions

1. **Authorization and budget gate first.** Before any Neon dev, VPS or paid-provider
   action, record explicit owner authorization for the stage and the target API/demo
   revision(s), plus the provider spend ceiling and the two-call trial budget
   (`DEMO_MODEL_SMOKE_PER_TESTER_LIMIT=1`, `DEMO_MODEL_SMOKE_GLOBAL_LIMIT=2`). Hard caps are
   3 per tester and 20 globally; each admitted failed/reserved attempt consumes a lifetime
   slot and each call has an 8 s / 128-token bound with no retry. Never raise limits to
   retry a failed call without a new budget decision.
2. **Dev compatibility proof before production migration.** Apply `20261226_0001` only to
   the Neon `dev` branch and verify both the candidate image and the currently deployed
   previous API image serve against the migrated dev schema: `/health/ready`, Research and
   Movie behavior, demo sign-in/session and the expected smoke route behavior. Record both
   digests, SHAs, schema revision and UTC times. This is the prerequisite for the guarded
   production `--rollback-compatible` release and for a possible API rollback proof; never
   run this proof against production Neon `main`.
3. **Stage the API release with the paid action disabled.** From a clean `master` checkout
   run the guarded digest release with `DEMO_MODEL_SMOKE_ENABLED=false` in `.env` and
   `ops/deploy.sh --rollback-compatible "$IMAGE_DIGEST"`. The script performs the migration
   as a release step, switches the API, verifies readiness/health and runs release smoke.
   Verify the protected smoke routes return `404` for an active tester while sign-in and
   existing API behavior remain healthy before any configuration change.
4. **Activate configuration only under the host lock.** Use the §8 locked
   configuration-only procedure (backup mode-600 `.env`, check recorded image, recreate only
   `api`, release smoke) to set the exact Origin
   `DEMO_MODEL_SMOKE_ALLOWED_ORIGIN=<PUBLIC_BASE_URL>` (no path or trailing slash),
   `DEMO_MODEL_SMOKE_ENABLED=true` and the trial lifetime limits. `DEMO_SESSION_SECRET` must
   remain set; `LLM_ENABLED=true` requires the existing valid provider configuration and
   provider connectivity checked before paid testing. Never print `.env`, credentials,
   container environment or the Nginx snippet.
5. **Publish the matching demo after API verification.** Publish a demo build from the same
   verified green `master` SHA through **React release** (manual workflow, or the reusable
   workflow as applicable) so the production page contains the real-action UI. Verify
   `/demo/manifest.json`, login/assets, authenticated `/demo/` and the fixed question from
   `GET` before any `POST`. The demo release path never changes the API container or
   database.
6. **Live TUI-006 uses dedicated temporary testers and minimal budget.** Provision at least
   two dedicated testers with a short lifetime; deliver keys out-of-band and record usernames
   only. Each tester signs in through `/demo/login/` over HTTPS, invokes the real fixed
   action once, sees a real bounded answer and nullable usage, and reads only their own
   history/totals. With limits 1/2 the third attempt is refused `429` without a provider
   call or row; revoking a tester invalidates their session (`401`). Record redacted HTTP
   statuses, usage/outcome counts and UTC times only — never keys, cookies, question/answer
   text or provider payloads.
7. **Rollback and final state.** First turn `DEMO_MODEL_SMOKE_ENABLED=false` through the same
   locked configuration procedure and verify smoke routes return `404` while the rest of the
   service remains ready. Demonstrate demo rollback to a previously published version and
   restore the matching version without touching API/DB. Demonstrate API digest rollback
   only after the dev proof shows the previous image serves on the migrated schema; never
   downgrade the schema or delete admitted rows; restore the target API digest. After the
   final manual API/demo revisions, seed `release-state-api` and ensure `release-state-demo`
   are non-expired artifacts for the final deployed SHAs for selective readiness. Leave the
   smoke disabled after acceptance unless the owner explicitly approves a continued trial.
8. **Evidence and closure.** Record redacted commands/results, UTC times, requested/served
   SHAs, digests, schema revision, stage timings, quota/revocation/rollback observations and
   aggregate monitoring counts in `tasks.md`. Correct the runbook if a documented command
   fails and rerun it. Check TUI-006 in `technical-ui-sprint.md` with dated evidence, verify
   no sensitive data is recorded, run strict OpenSpec validation and archive only after all
   live evidence is complete.

## Risks / Trade-offs

- **[Migration or release regression]** → Keep the paid action disabled, complete the dev
  proof on both images, use the guarded `--rollback-compatible` release, verify health and
  existing endpoints before activation, and stop for §8 recovery on any regression.
- **[Paid provider spend or failed attempts]** → Explicit owner spend ceiling, hard caps
  3/20 and trial 1/2, 8 s/128-token per-call bound, no retries; failed attempts consume a
  slot and require a new budget decision before any retry.
- **[Secret or user-content leakage in evidence]** → Never record keys, cookies, answer
  text, prompts or provider payloads; use the runbook's aggregate SQL with production
  `main` explicitly selected and redact all evidence.
- **[API rollback blocked by schema compatibility]** → The dev proof covers the previous
  image against the migrated schema; if the guarded path still cannot prove/rollback, record
  the limitation and restore the target digest through the documented reviewed path; never
  downgrade data.
- **[Selective release state becomes stale after manual releases]** → Refresh both state
  artifacts after the final API/demo revisions; `ops-022` remains responsible for the full
  selective live acceptance evidence.

## Migration Plan

1. Owner authorization and redacted baseline; Neon dev migration proof with both images.
2. Guarded production API release with smoke disabled; verify migration/health/existing
   routes; activate locked configuration and trial budget; publish matching demo.
3. Two-tester live acceptance, quota/isolation/revocation, flag-off, demo/API rollback and
   restore, read-only aggregate monitoring.
4. Refresh selective state artifacts; record evidence and runbook corrections; update
   TUI-006; validate and archive. Production data is never downgraded; the technical smoke
   is left disabled after closure unless the owner explicitly approves otherwise.
