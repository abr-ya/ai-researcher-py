# Tasks

Each owner-run task that touches production requires explicit owner approval for its
specific action. Preserve redacted evidence only; never record environment values,
credentials, cookies, Math session tokens, roots, questions, or answers. Do not make a
provider call in this change.

## 1. Backlog and status alignment

- [x] 1.1 Reconcile the Math Tutor v0.1 and v0.2 current-status summaries with completed `ops-022` and `ops-025` evidence; mark `feature-038` In Progress while its change directory exists. Verification: current summaries identify `ops-022` and `ops-025` as archived, retain dated historical acceptance evidence, and resolve the archive paths; `git diff --check` passes.
- [x] 1.2 Confirm the release boundary in product documentation: MATH-010 is the only remaining v0.1 task, `ops-028` is independent, and the local v0.2 UX is not part of this release. Verification: `openspec list --json` reports only `feature-038` active; `openspec/backlog.md` has one In Progress row; product docs keep `ops-028` and local `feature-039` outside the MATH-010 release scope.

## 2. Production preflight and release decision

- [ ] 2.1 **Owner-run, read-only.** Record the running API digest and OCI revision, Alembic head, served demo source SHA, `/health/ready`, API/demo health, Math Tutor enablement state, smoke flag state, serving replica/worker count, release state, and available rollback targets. Read configuration presence without printing `.env` or container environment values. Verify the baseline is redacted and the one-worker/one-replica constraint is satisfied.
- [ ] 2.2 **Owner-run, read-only.** Reconcile the baseline against archived `feature-033`, `ops-022`, `ops-025`, and `ops-026`; identify the exact v0.1 API/demo pair to accept or publish and confirm it is compatible with the recorded schema and rollback targets. Verify the exact candidate's required CI/release checks are green before any publication.
- [ ] 2.3 Record the owner's explicit decision for the final production state and any required mutation (API publication, React publication, Math flag/Origin configuration, or no-op acceptance of the already-served pair). Verification: the decision names the action and target; no mutation starts before it is recorded. Do not infer this decision from the earlier pilot authorization.

## 3. Controlled release

- [ ] 3.1 After the target `master` commit is owner-approved and its required CI is green, publish only the component the preflight found necessary, through its existing release workflow. For a demo publication, use the exact full source SHA and `react-release.yml`; for an API publication, use the existing verified digest path. If the currently served pair is already the approved candidate, record that decision and do not redeploy either component. Verification: release output reports success and the served identities match the approved API digest/revision and demo source SHA, or the preflight-backed no-op decision is recorded.
- [ ] 3.2 If the approved final state requires a Math Tutor configuration change, apply only the approved values through the locked mode-600 backup procedure in `docs/ci-cd/deployment.md` §7a. Otherwise, verify the existing state. Verification: `/health/ready` is ready/connected, the container is healthy, and read-back confirms only the expected setting state without exposing secret values.

## 4. HTTPS acceptance and product closure

- [ ] 4.1 **Owner-run, hosted smoke.** Run the documented release smoke against the approved deployment and verify the protected Math Tutor flow with an existing active tester: sign-in, create an exercise, submit a wrong and an equivalent step, request a hint, solve, and start a fresh exercise. Verify expected safe behavior, no browser API key, and no secret/private session data in evidence. Reuse earlier accepted model-question evidence; make no provider call.
- [ ] 4.2 Verify Research and Movie authorization/regression probes, service health/readiness, demo manifest/API identity pair, and rollback readiness. Verification: all probes match their existing contracts, the deployed identities match task 3.1, and the existing `ops-022` demo plus `ops-025` API rollback evidence still matches the available targets; record any mismatch as a blocker.
- [ ] 4.3 Record the final release decision, deployed identities, environment, UTC time, smoke result, and redacted evidence in this change. Update the product todo and status to mark MATH-010 complete only if all required gates pass. Verify the final product documents agree and strict OpenSpec validation passes.

## Workflow follow-up

- Archive this change after every tracked task passes and the owner approves the archive-stage commit.
- In the archive commit, mark the `feature-038` row Done in `openspec/backlog.md`, set the Math Tutor v0.1 product status to complete, and update any v0.2 hosted-release gate that depends on v0.1 closure.
