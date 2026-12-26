# Proposal

## Why

`ops-018-react-production-release` delivered a tested manual React release workflow and operator runbook, but its production channel and demo hosting have not yet been activated and exercised. The live path must be proven before `ops-019-selective-demo-release` can safely automate it.

## What Changes

- Install the already reviewed, root-owned React release trigger, renamed artifact helper, publisher copy, and tracked Nginx site on the VPS; verify their identities and narrow command behavior without changing the existing API deploy credential.
- Activate demo hosting in the documented order: confirm the deployed API migration, configure the host-only gateway key snippet and demo session secret, recreate the API service when required, and validate HTTPS behavior and tester access.
- Configure the `react-production` GitHub Environment with its dedicated SSH credential and fixed host metadata, restricted to `master`; keep application secrets on the VPS.
- Run an authorized release from an exact green `master` SHA, verify the served SHA, assets, gateway refusal, stage timings and API/database invariants, then exercise rollback to a previously published demo version and record the result.
- Record redacted evidence and any corrections needed to make the runbook executable as written. Do not mark the change complete until the live release and rollback are verified.

Out of scope: automatic target selection and orchestration (`ops-019`), API behavior or schema changes, new browser features, tester invitations beyond the minimum needed for verification, and paid model smoke calls.

## Capabilities

### New Capabilities

None. This change activates and verifies the existing `demo-artifact-delivery` and `demo-hosting` capabilities.

### Modified Capabilities

None. The published requirements already cover the manual release, guarded delivery, HTTPS verification and rollback. This change opts out of spec deltas with `skip_specs: true`.

## Impact

- Layers: `deploy`, `ci`, `docs`; no application code or wire-contract change is planned.
- Production host: root-owned release files, Nginx configuration, host-only secrets, demo versions and the existing API container's environment.
- GitHub: dedicated `react-production` Environment; the API `production` Environment stays unchanged.
- Evidence: `tasks.md`, `docs/ci-cd/react-demo-release.md` and the runbook if live verification reveals a correction.
