# Tasks

Each owner-run task that touches production requires explicit owner approval for its
specific action. Preserve redacted evidence only; never record environment values,
credentials, cookies, Math session tokens, roots, questions, or answers. Do not make a
provider call in this change.

## 1. Backlog and status alignment

- [x] 1.1 Reconcile the Math Tutor v0.1 and v0.2 current-status summaries with completed `ops-022` and `ops-025` evidence; mark `feature-038` In Progress while its change directory exists. Verification: current summaries identify `ops-022` and `ops-025` as archived, retain dated historical acceptance evidence, and resolve the archive paths; `git diff --check` passes.
- [x] 1.2 Confirm the release boundary in product documentation: MATH-010 is the only remaining v0.1 task, `ops-028` is independent, and the local v0.2 UX is not part of this release. Verification: `openspec list --json` reports only `feature-038` active; `openspec/backlog.md` has one In Progress row; product docs keep `ops-028` and local `feature-039` outside the MATH-010 release scope.

## 2. Production preflight and release decision

- [x] 2.1 **Owner-run, read-only.** Record the running API digest and OCI revision, Alembic head, served demo source SHA, `/health/ready`, API/demo health, Math Tutor enablement state, smoke flag state, serving replica/worker count, release state, and available rollback targets. Read configuration presence without printing `.env` or container environment values. Verify the baseline is redacted and the one-worker/one-replica constraint is satisfied.
- [x] 2.2 **Owner-run, read-only.** Reconcile the baseline against archived `feature-033`, `ops-022`, `ops-025`, and `ops-026`; identify the exact v0.1 API/demo pair to accept or publish and confirm it is compatible with the recorded schema and rollback targets. Verify the exact candidate's required CI/release checks are green before any publication.
- [x] 2.3 Record the owner's explicit decision for the final production state and any required mutation (API publication, React publication, Math flag/Origin configuration, or no-op acceptance of the already-served pair). Verification: the decision names the action and target; no mutation starts before it is recorded. Do not infer this decision from the earlier pilot authorization.

### 2027-01-02, task 2.1 production baseline

- Owner-provided read-only VPS checks confirm `MATH_TUTOR_ENABLED=true` and the demo Origin is configured; the Origin value was not printed. `docker compose ps` shows one healthy API container (`ai-researcher-api-1`), and `docker top` shows one uvicorn worker with no `--workers` override.
- Combined with the same-day baseline and restore evidence in archived `ops-025`: API digest/image ID `sha256:9cacdcd7c76a76d22f4c1aaac84683a09b11b0615c396a2944ac48c6364560ec`, OCI revision `c739504b4f813f359ebc677144c8f9173489f69f`, Alembic `20261226_0001 (head)`, served demo SHA `12513212192bde4ec432620dd7a433c681fe6f96`, `/health/ready` ready/connected, release state current matching the running digest and previous digest `sha256:571545455d64856d931b43d3cad16008eddb4ebd11ca35981315b31e65ef936e`, and `DEMO_MODEL_SMOKE_ENABLED=false`. The previous API digest was verified available and rollback/restore passed in `ops-025`; demo rollback/restore targets and invariants passed in `ops-022`. No secret/configuration values were recorded.

### 2027-01-02, task 2.2 candidate reconciliation

- Candidate is the already-served pair: API image digest `sha256:9cacdcd7c76a76d22f4c1aaac84683a09b11b0615c396a2944ac48c6364560ec`, OCI revision / master commit `c739504b4f813f359ebc677144c8f9173489f69f` (PR #59), and React source SHA `12513212192bde4ec432620dd7a433c681fe6f96` (PR #57). Both commits are ancestors of the checked-out `master` and `origin/master` at `41cf88fb63e2fc8340d7fe897e8aba8cad966dcb`.
- Release gates are satisfied by the recorded successful deployments and workflow contracts: API `release.yml` only selects a successful push CI run on `master`; `react-release.yml` verifies an exact successful push CI run, runs `npm test` and `npm run build`, verifies artifact provenance, then publishes and checks HTTPS. The served API was restored successfully and is healthy; the demo manifest and login remained healthy. The current schema is `20261226_0001 (head)`. `ops-025` verified API rollback to the available `571545...` digest and restore; `ops-022` verified demo rollback to `fa9e549...` and restore. `ops-026` supplies the gateway/auth lifecycle QA and reports no release-pair conflict. Therefore the currently served pair is compatible with the recorded schema and available rollback targets; no component publication is indicated by this preflight.

### 2027-01-02, task 2.3 owner decision

- Owner decision: keep the Math Tutor pilot enabled for active invited testers (`MATH_TUTOR_ENABLED=true`, configured exact demo Origin); do not disable the hosted flow after v0.1 acceptance. Accept the currently served API/demo pair recorded in task 2.2 without republishing either component or changing production configuration. Existing access controls and quotas remain in force, including at most three unexpired demo sessions per tester (not a three-tester cap), the 40-message session budget, and the documented question rate limits.

## 3. Controlled release

- [x] 3.1 After the target `master` commit is owner-approved and its required CI is green, publish only the component the preflight found necessary, through its existing release workflow. For a demo publication, use the exact full source SHA and `react-release.yml`; for an API publication, use the existing verified digest path. If the currently served pair is already the approved candidate, record that decision and do not redeploy either component. Verification: release output reports success and the served identities match the approved API digest/revision and demo source SHA, or the preflight-backed no-op decision is recorded.
- [x] 3.2 If the approved final state requires a Math Tutor configuration change, apply only the approved values through the locked mode-600 backup procedure in `docs/ci-cd/deployment.md` §7a. Otherwise, verify the existing state. Verification: `/health/ready` is ready/connected, the container is healthy, and read-back confirms only the expected setting state without exposing secret values.
- [x] 3.3 Move the active step form and help controls between the remaining counts and dialogue. Update the `demo-client` requirement and add a focused DOM-order test. Verification: React test and build pass, strict OpenSpec validation passes, and no server behavior changes.
- [x] 3.4 Record the owner's final release boundary: accept the already-served API/demo pair for Math Tutor v0.1 and treat the locally verified control-order change as a visual follow-up for normal frontend delivery, not a MATH-010 publication gate. Verification: record both identities and do not claim the new layout is hosted.

### 2027-01-02, controlled release decision and configuration verification

- Task 3.1 completed as an approved no-op: the served API digest/revision and demo source SHA match the accepted pair in task 2.2, so neither component was republished. Current API and React release evidence satisfies the exact-master CI/release gates described by their workflows.
- Task 3.2 required no configuration mutation. Owner-provided running-container read-back confirms Math Tutor enabled and Origin configured; the same-day VPS baseline records one healthy API container and `/health/ready` as ready/connected. No values or secrets were exposed.

### 2027-01-02, owner-directed UI order and revised demo release target

- The owner accepted the current v0.1 deterministic hints and bounded free-question fallback, including one degraded response followed by a successful model explanation. Improving their teaching quality is outside this change.
- The owner then requested that the active step form and help controls appear directly after the remaining counts and before the dialogue. This local React change passed 31 focused component tests, production build and strict OpenSpec validation; it is not yet hosted. On 2027-01-02 the owner explicitly accepted the served v0.1 pair and removed a separate publication/hosted-layout check from MATH-010. Normal frontend delivery after merge will publish the visual change; its deployment is not claimed here. The accepted API digest and Math Tutor configuration do not change.

## 4. HTTPS acceptance and product closure

- [x] 4.1 Reuse the complete protected HTTPS learner journey in archived `feature-033` and the same-day owner-run release smoke for the accepted served pair. Record the owner's decision that the local visual reorder needs no separate MATH-010 hosted smoke; do not claim it is hosted or make another provider call.
- [x] 4.2 Verify Research and Movie authorization/regression probes, service health/readiness, accepted demo manifest/API identity pair, and rollback readiness from the same-day smoke and archived `ops-022`/`ops-025` evidence.
- [x] 4.3 Record the final release decision, deployed identities, environment, UTC time, smoke result, owner acceptance and redacted evidence. Update the product todo and status to mark MATH-010 complete; verify product documents agree and strict OpenSpec validation passes.

### 2027-01-02, hosted smoke and authorization probes (task 4.2 partial)

- At `2027-01-02T12:36:54Z`, owner-run `ops/smoke-test.sh --release` against the production HTTPS base passed `12/12`: liveness/readiness, Research authorization and CRUD, HTTP redirect, TLS, no API key in container logs, and healthy container. The temporary Research record was deleted and its follow-up read returned `404`. The report is `ops/smoke-report-20270102-123654.txt`.
- Owner-run unauthenticated `POST /api/v1/movie-research/query` returned `401`; no API key or provider call was used. The complete protected learner journey had already passed in archived `feature-033`: sign-in/create, wrong and equivalent steps, two hints, live model explanation, solve and fresh exercise. The owner accepted this existing hosted evidence for MATH-010 without another journey.
- Owner-reported later browser feedback: a hint returned a generic deterministic principle and a free question returned the reviewed `fallback` (`degraded=true`), with remaining message count reduced. The prompt, exercise and answer are intentionally omitted. This later partial interaction does not replace the complete archived `feature-033` journey.
- Owner-provided safe running-container checks: `llm_enabled=true`, provider key configured. At `2027-01-02T12:38:27Z`, `math_tutor_question` logged `fallback`, `degraded=true`, two model requests, one tool call, 8356 ms, token usage unknown. At `12:42:30Z`, the same path logged `explanation`, `degraded=false`, two model requests, one tool call, 5785 ms, 1286 input / 556 output tokens. The first event is consistent with the second provider request failing near the 8-second total provider deadline; the safe summary does not distinguish timeout from another request exception or invalid output. The second event proves the model path is not globally disabled. The owner accepted this bounded v0.1 behavior.

### 2027-01-02T12:58Z, final product release decision

- Math Tutor v0.1 is accepted as complete on the already-served production pair: API `sha256:9cacdcd7c76a76d22f4c1aaac84683a09b11b0615c396a2944ac48c6364560ec` (revision `c739504b4f813f359ebc677144c8f9173489f69f`), demo `12513212192bde4ec432620dd7a433c681fe6f96`, schema `20261226_0001`. The 2027-01-02 HTTPS release smoke passed 12/12; Research and Movie unauthenticated probes returned 401; archived `feature-033` supplies the complete hosted learner journey and model evidence; `ops-022` and `ops-025` supply selective rollback/restore evidence. Math Tutor remains enabled for invited testers under the existing quotas.
- The control-order change committed locally in `80ebfce` and its documentation alignment in `835510a` are not in the served demo SHA. The owner explicitly decided this visual change does not block MATH-010 closure; normal PR/merge/release will deliver it later. No new VPS mutation or provider call was made for this closure.

## Workflow follow-up

- Sync the `demo-client` delta and archive this change after strict validation. In the archive commit, mark the `feature-038` row Done in `openspec/backlog.md`, set Math Tutor v0.1 product status to complete, and update the v0.2 hosted-release gate that depended on v0.1 closure.
