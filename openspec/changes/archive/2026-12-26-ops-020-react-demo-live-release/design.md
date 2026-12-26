# Design

## Context

See `proposal.md`. `ops-018` has already shipped the `workflow_dispatch` release, dedicated SSH channel, staged publisher, HTTPS verifier and runbook. The host still needs the updated installed copies and the `react-production` Environment; the demo session and gateway require host-only secrets. The existing `demo-artifact-delivery` and `demo-hosting` specs define the behavior to verify.

## Goals / Non-Goals

**Goals:** Prove that the documented host setup, narrow delivery channel, exact-SHA workflow, HTTPS checks and rollback work on the live service, with redacted evidence and without changing API deployment state during the demo release.

**Non-Goals:** Implement a new release mechanism, change the API or database schema, automate selection between API and demo releases, or send a paid model request.

## Decisions

1. **Use the existing runbook and scripts as the installation source.** Record the installed files' owner, mode and checksum against the checked-out, released `master` revision. Do not copy from the unmerged `ops-020` branch or rebuild on the VPS. This proves the already reviewed `ops-018` path rather than introducing a second one.
2. **Capture a read-only baseline before activation.** Record the running API image digest, Alembic revision, `/health/ready`, current demo symlink (if any), API deploy trigger checksum and the host's relevant service/configuration state without printing any secret. Compare these after the demo release and rollback. This distinguishes expected API container recreation needed for `DEMO_SESSION_SECRET` from later frontend-only release invariants.
3. **Activate in the documented dependency order.** Confirm the `demo_testers` migration is deployed; install the gateway snippet before the tracked Nginx file; install/retain a 32-character-or-longer session secret and recreate the API container through the documented guarded release path if the value changes. Validate Nginx syntax before reload, then check HTTPS login and protected gateway behavior. Avoid displaying `.env`, the snippet or GitHub secret values.
4. **Keep the dedicated release credential separate.** Configure only `DEPLOY_SSH_KEY` and `DEPLOY_KNOWN_HOSTS` as `react-production` Environment secrets, the five documented host variables, and a `master` deployment branch restriction. Validate the host key independently and exercise malformed/unauthorized commands through the dedicated key. Compare the API deploy trigger and account with the baseline.
5. **Use two published versions when rollback has no prior target.** Select exact green `master` SHAs supported by the workflow. If a valid previous version is present, release one newer target; otherwise publish an older eligible baseline and then the target. Record each workflow run's requested/served SHA and stage timings. Roll back to the prior published SHA using the documented command, verify it is served, then republish the target so the host ends at the intended version. Do not treat rollback to an identical SHA as evidence.
6. **Keep live evidence in the change.** Put UTC times, redacted commands/results, workflow URLs or run IDs, source SHAs, served SHAs, API digest and database revision comparisons in `tasks.md`. Correct the runbook in this change if a documented command is wrong, then verify the corrected command. No credential values enter Git.

## Risks / Trade-offs

- **[Missing access to the VPS or GitHub Environment]** → Complete read-only/local checks first; leave the live task open and report the exact access gap. Do not claim activation from offline checks.
- **[Nginx reload or API recreation interrupts testers]** → Test the site file with `nginx -t`, retain the prior file and release state for recovery, and use the guarded API release procedure. Recheck `/health/ready` and existing API HTTPS endpoints immediately afterward.
- **[No older eligible or published revision exists]** → Do not claim rollback evidence until a distinct earlier version is published and the previous symlink target is verified.
- **[A post-switch check fails]** → Report the failed workflow, restore the previous demo pointer with the documented command, verify HTTPS identity, and retain the failing run as evidence. Never reverse an Alembic migration automatically.

## Migration Plan

1. Read-only host/GitHub inventory and baseline; confirm a green `master` SHA and the deployed migration.
2. Install/update only the documented host release files, activate the gateway and session configuration, and verify host and HTTPS checks.
3. Configure the `react-production` Environment and test narrow-channel rejection.
4. Run the exact-SHA workflow, verify release identity and invariants, exercise rollback to a distinct prior version, then restore the intended target and record evidence.

Rollback for host activation uses the retained previous Nginx site file and the documented guarded API recovery path if activation fails; demo publication rollback switches only the `current` symlink to a verified older version.
