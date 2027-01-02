# Design

## Context

See `proposal.md` for the release goal. Math Tutor v0.1 behavior is already specified by `math-tutor-session-api`, `math-tutor-demo-access`, and `demo-client`; its hosting and release paths are covered by `demo-hosting`, `automatic-demo-deployment`, `production-deployment`, and the React/API deployment runbooks. The v0.1 acceptance, MT20 rollback/restore, expanded gateway QA, and post-release QA prerequisites are complete in archived `feature-033`, `ops-022`, `ops-026`, and `ops-025`.

The latest owner-provided production evidence is from 2027-01-02: the API digest and image ID were `sha256:9cacdcd7c76a76d22f4c1aaac84683a09b11b0615c396a2944ac48c6364560ec`, OCI revision `c739504b4f813f359ebc677144c8f9173489f69f`, schema `20261226_0001 (head)`, demo source SHA `12513212192bde4ec432620dd7a433c681fe6f96`, healthy readiness, and `DEMO_MODEL_SMOKE_ENABLED=false`. That QA did not capture the current Math Tutor feature flag or re-confirm the serving topology; the release preflight must read them safely before any mutation.

## Goals / Non-Goals

**Goals:**

- Make the current release decision from an exact, redacted production baseline and the completed prerequisite evidence.
- Preserve the existing API and demo contracts, use the existing release paths, and avoid unnecessary component redeploys.
- Obtain owner approval before any production configuration or publication action.
- Verify the approved API/demo pair and a bounded HTTPS learner flow, then record evidence sufficient to close MATH-010.
- Keep the Math Tutor v0.2 learner UX release separate.
- Put the active learner's step form and help above the dialogue in the React demo, without changing server behavior.

**Non-Goals:**

- Add or change API routes, Math Tutor behavior, quotas, provider settings, schema, workers, identities, or deployment mechanisms.
- Make a new provider call or raise the existing smoke budget.
- Add further v0.2 UX behavior or change the current deterministic hints and bounded free-question fallback.
- Run `ops-028` extended selective-release failure, retention, or readiness QA as a condition of MATH-010.

## Decisions

1. **Use existing component release paths.** The API and React demo are released independently. Reuse the React `workflow_dispatch` workflow for a demo publication and the existing verified digest release path for an API publication. Do not rebuild or redeploy the API when the current deployed digest already contains the accepted v0.1 implementation and no API change is part of this feature. If the current pair is incompatible or requires an API code change, stop and scope that change separately.

2. **Choose the release action from the preflight.** Record the served API digest/revision, Alembic head, demo manifest SHA, readiness, feature configuration state, worker/replica count, and available rollback targets without printing environment values. If the already-served pair is the intended approved v0.1 candidate, verify it in place. Otherwise publish only the needed compatible component through its existing path after CI and owner approval.

3. **Keep production mutation behind a fresh owner gate.** Historical approval to continue the Math Tutor pilot is evidence, not blanket authorization for a new release action. Before changing `.env`, recreating the API, or publishing an artifact, record the owner's explicit approval for that exact action and intended final Math Tutor enablement. Follow the locked, mode-600 backup procedure in `docs/ci-cd/deployment.md` §7a for configuration changes. Do not display or copy secret values into evidence.

4. **Use a deterministic HTTPS smoke without another model call.** Run the documented release smoke and verify the protected learner flow with an existing active tester: sign-in, create an exercise, submit a wrong and an equivalent step, request a hint, solve, and start a fresh exercise. Reuse the accepted bounded live-question evidence from `feature-033`/`feature-037`; do not call the provider in this release smoke.

5. **Reuse rollback proof when targets are unchanged.** `ops-022` proves demo rollback/restore and MT20 compatibility; `ops-025` proves API digest rollback/restore and schema/data preservation. Compare those recorded targets and invariants with the current preflight. Do not repeat a destructive rollback drill unless the release target or compatibility conditions have materially changed; follow the existing runbooks if a release or smoke fails.

6. **Close product state only after hosted evidence.** Keep MATH-010 unchecked and the OpenSpec backlog row In Progress until the release decision, deployed identities, HTTPS smoke, rollback readiness, and redacted evidence are complete. Archive the change and mark its OpenSpec backlog row Done in the archive commit; then mark MATH-010 complete and update the MVP status.

7. **Adjust the active workspace order.** The owner accepted current v0.1 hint and free-question behavior and requested the step form and help immediately after the remaining counts, before the bounded dialogue. Keep the existing component behavior and responsive styles; verify the DOM order in a client test. This supersedes the earlier no-op demo-publication decision: the API can remain on its current digest, while the changed React demo needs a new exact-master CI check and publication before hosted closure.

## Risks / Trade-offs

- [The current feature flag, topology, or served component pair differs from historical evidence] → Capture them in a read-only preflight and stop for a scoped decision if compatibility is not demonstrated.
- [A release or HTTPS smoke fails] → Do not claim release success; use the existing component-specific recovery runbook and record the actual served identities.
- [A tester action exposes private learner data or a secret in evidence] → Record only statuses, versions, timings, counts, and redacted results; do not capture credentials, cookies, tokens, roots, questions, or answers.
- [Publishing while a user session is active discards process-local Math sessions] → Schedule any API recreation in an owner-approved window and warn testers through the existing operational procedure; no database migration is planned.

## Migration Plan

No database migration is required. After this branch's planning and implementation are reviewed and merged by the owner, wait for the exact `master` commit's CI and applicable release checks. Obtain approval for the exact React publication, publish its verified source SHA through `react-release.yml`, run the documented health/release and deterministic Math Tutor HTTPS smoke, and record the unchanged API digest/revision plus the new served demo source SHA. On failure, stop and follow the React rollback instructions; do not retry an uncertain release blindly. Close and archive MATH-010 only after the final state matches the approved release decision.
