# Proposal

## Why

The hosted Math Tutor technical page currently proves sign-in and static delivery but still shows only local fixtures. This change builds and verifies offline a bounded model interaction attributed to the tester and recorded in PostgreSQL; the separate hosted acceptance will prove the complete browser-to-provider-to-database path before product tutoring behavior is built.

## What Changes

- Add a disabled-by-default, demo-only fixed-question model action under the existing protected `/api/demo/v1/` gateway. The server owns the question, output/deadline limits and run budget; no free-form prompt is accepted.
- Record each admitted attempt with its server-verified tester ID, fixed question ID, bounded answer or safe failure outcome, time and provider-reported usage when available. Expose only that tester's recent records and totals through a protected read operation.
- Replace the production page's fixture-only claim with an explicit technical smoke action and idle, pending, result, failure and history states. Keep development fixtures clearly labeled as samples.
- Verify the new Alembic migration, authorization/isolation, quotas, failure handling and client behavior offline; document the controlled production activation path. Neon dev compatibility proof, production release and bounded live acceptance are separate `ops-023-math-demo-live-acceptance` work.

No existing public Research or Movie route changes. Out of scope: Math equation generation or grading, learner-entered prompts, general chat, public enrollment, a new LLM provider, analytics beyond the fixed smoke, host-wide hardening, changes to the selective-release workflow, and hosted activation or acceptance (tracked by `ops-023`).

## Capabilities

### New Capabilities

- `demo-model-interaction`: Fixed, feature-gated model smoke, per-tester attribution and bounded interaction history.

### Modified Capabilities

- `demo-client`: The protected technical page gains a real smoke action and distinguishes actual responses/usage from local fixture previews.

## Impact

Affected layers: `api` (new demo routes and schemas), `db` (Alembic table, model and repository), `auth` (reuse verified tester session and ownership checks), `deploy` (feature flag, controlled activation and smoke/rollback runbook), `ci` (offline API/client/migration tests), and `docs` (technical sprint evidence and demo usage). The existing provider-neutral LLM contract, production gateway and independent demo release channel are reused. Application credentials remain on the VPS; CI uses fakes and a disposable PostgreSQL database.
