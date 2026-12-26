# Proposal

## Why

`feature-036-math-demo-model-record` implemented and verified offline the protected
fixed-question model smoke, durable per-tester interaction records, usage display and the
matching technical page, but TUI-004–005 are not proven on the hosted path and TUI-006
remains open. The production API does not yet carry migration `20261226_0001`, the paid
action is correctly disabled by default, the currently published demo predates the real
action UI, and after any manual API/demo release the selective release-state baseline has
to be refreshed. `ops-023-math-demo-live-acceptance` performs the authorized live proof
without adding product tutoring behavior or unbounded spend.

## What Changes

- Obtain explicit owner authorization and a provider spend ceiling before any Neon dev,
  VPS, or paid-provider action; record a redacted production baseline and the exact target
  API/demo release SHA(s) and digests.
- On the Neon **dev** branch only, apply additive migration `20261226_0001` and prove both
  the candidate API image and the previously deployed API image serve on the migrated dev
  schema (health, existing Research/Movie/demo-session behavior and expected smoke-route
  behavior).
- Release the verified API digest through the guarded manual digest path with
  `DEMO_MODEL_SMOKE_ENABLED=false` and `--rollback-compatible` after the dev proof; verify
  migration, readiness, existing API/demo behavior and `404` smoke-route refusal.
- Activate the exact public HTTPS Origin and bounded trial budget
  (`DEMO_MODEL_SMOKE_PER_TESTER_LIMIT=3`, `DEMO_MODEL_SMOKE_GLOBAL_LIMIT=20`, provider
  spend ceiling 20 ₽) through the locked configuration-only procedure; publish the
  matching verified demo build through the **React release** workflow.
- Provision at least two dedicated temporary testers and perform the two-tester TUI-006
  hosted acceptance: sign-in, page load, fixed GET, real model answer/usage, own record and
  history isolation, quota `429`, revocation refusal, flag-off, and refresh of per-component
  selective release-state artifacts.
- Fix the production root logging handler discovered during acceptance (stderr stream handler
  plus regression test) so the redacted `demo_model_smoke` events reach container logs.
- Defer the destructive demo/API rollback-restore drills and post-deploy production
  aggregate/log verification to low-priority follow-up `ops-025-math-demo-post-release-qa`
  after the core hosted path passed; record the existing compatibility proof and redacted
  evidence.
- Record all evidence in redacted form, update `docs/capabilities/math-tutor/technical-ui-sprint.md`
  (TUI-006) and the deployment runbook if a command differs, then archive this change.

Out of scope: new product behavior, migrations, API contracts or provider/model changes;
Math Tutor teaching behavior or learner-entered prompts; new authentication channels;
changes to the selective release workflow (`ops-022` owns selective live acceptance);
host-wide SSH/firewall hardening; destructive rollback drills and post-deploy aggregate/log
QA (deferred to `ops-025`); unbudgeted retries; paid calls without explicit owner
approval; checking or recording tester keys, cookies, answer text or provider payloads.

## Capabilities

### New Capabilities

None. This change activates and verifies the existing `demo-model-interaction`,
`demo-client`, `demo-artifact-delivery`, `demo-hosting` and selective release capabilities;
no spec-level behavior change is declared (`skip_specs: true`).

### Modified Capabilities

None.

## Impact

- Affected layers: `deploy` (Neon dev proof, guarded API release, locked config recreation,
  demo release, rollback compatibility evidence), `db` (application of existing additive
  migration `20261226_0001`, no schema code change), `api` (activation of existing
  disabled-by-default routes and root logging-handler fix), `docs` (runbook corrections and
  TUI-006 evidence); no `research`, `auth` or `ci` contract redesign.
- Production resources: `/opt/ai-researcher/.env` (mode `600`), the guarded API release
  state/log, the matching demo version under `/opt/ai-researcher-demo`, temporary tester
  rows, `demo_model_interactions` rows and the GitHub Actions release-state artifacts.
- Owner gate: no VPS, Neon dev or paid-provider action until the owner authorizes that
  stage and the spend ceiling. Evidence is redacted; credentials stay out of Git, GitHub
  and logs.
