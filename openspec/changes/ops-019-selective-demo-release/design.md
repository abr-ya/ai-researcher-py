# Design

## Context

This change builds on two verified paths: the automatic API release
(`openspec/specs/automatic-image-deployment/`, driven by `release.yml`'s
`workflow_run` chain and the forced-command trigger of `ops-011`) and the manual demo
release assembled by `ops-017-automatic-demo-deployment` (packaged artifact, restricted
delivery channel and staged publication under the host release lock) and
`ops-018-react-production-release` (workflow_dispatch delivery/publish wiring, the
`react-production` Environment and bounded HTTPS verification). Today `release.yml`
publishes and deploys the API on every successful CI run for a `master` push, regardless
of what changed; the demo is not part of that pipeline at all. The DEP-001 audit (done
under `ops-017`) records the actual workflow semantics this change must respect.

## Goals / Non-Goals

**Goals:**

- One selection step, fed by per-component last-deployed state, that turns a verified
  `master` update into the correct subset of releases — demo only, API only, both, or
  none — without a human decision in the loop.
- Combined releases in a fixed, safe order with per-component failure isolation.
- Release state that survives failed and skipped releases, so pending changes are never
  silently dropped.

**Non-Goals:**

- New delivery or publication mechanics - everything `ops-017` and
  `ops-018-react-production-release` built is reused as is.
- Host account/key provisioning and Nginx configuration; paid-endpoint smoke checks
  without explicit authorization.
- Any automatic reversal of database migrations; contract-breaking frontend/API changes
  keep requiring an explicit compatibility plan in their own change.
- Authorized real selective releases, isolated live failure/recovery checks and
  operational-readiness evidence — deferred to `ops-022-selective-demo-release-live-acceptance`.
  This change proves the implementation with offline unit and workflow-contract tests.

## Decisions

1. **Per-component release state lives in GitHub Environment variables, written by the
   successful release jobs themselves.** Each component's job stores its deployed full
   SHA (for the API, alongside the digest) as an environment variable after the host
   confirms success — the API job already receives `HOST_RELEASE_RESULT`; the demo job
   gains the equivalent from the `ops-017`/`ops-018` publication result. Selection reads these
   variables and fails closed when one is missing. Alternatives considered: committing a
   state file to the repository (noisy commits racing `master`) and querying the host
   through a read-only forced command (a second channel and a second trust path for
   information the workflow itself produced). Environment variables keep the writer and
   the reader on the same side, and a missing variable is exactly the fail-closed case
   the spec demands.

2. **Selection is a new head job of the existing `workflow_run` pipeline, not a new
   workflow.** A `select` job runs after the CI workflow completes successfully for a
   `master` push, computes `git diff --name-only <component-last-deployed>..<head>`
   against audited path sets (Python/API runtime inputs; demo sources, lockfile and
   frontend build inputs; shared contract and release infrastructure; documentation),
   and exposes the resulting targets as job outputs that gate the publish and deploy
   jobs. Multi-commit pushes are handled naturally by the range; unknown ancestry
   (force-push history or a state variable pointing at a non-ancestor) fails closed with
   a reviewed full release as reconciliation. This keeps one pipeline, one trigger and
   one serialization story. Alternative: a separate orchestration workflow — rejected as
   a second moving part that must duplicate the eligibility checks the API pipeline
   already owns.

3. **Selective API release is a change to the `publish` job's gate, audited first.**
   Today `publish` runs on every successful `master` CI run; after this change it runs
   only when the selection includes the API. The DEP-001 audit must confirm that skipping
   publication for a SHA cannot strand state (for example a later range that includes
   the skipped commit must still deploy it — which the range diff in decision 1
   guarantees). The `docker publish` identity checks (refuse to replace an existing SHA
   tag) are untouched, so an unchanged API republished by a manual redeploy stays safe.

4. **Combined ordering via job dependencies, not host-side choreography.** The demo job
   `needs` the API deploy result: API failure → the demo job is skipped, the demo is never
   switched; demo failure → the demo job restores the previous pointer (the `ops-017`
   rollback path) and reports whether the API revision is compatible with the restored
   demo, leaving a coordinated recovery to the reviewed manual path when it is not. Each
   component keeps its own concurrency group; the shared host release lock already
   serializes the actual host transactions, and within one run the ordering is enforced
   by `needs`.

5. **Path filters select targets; they do not certify compatibility.** The selection
   tells which components changed, not that a changed API is compatible with the deployed
   demo. Contract-touching changes must carry their own compatibility or migration
   decision in their change proposal; the release reports make a mismatch visible
   immediately (served revisions and outcomes per component), and the reviewed manual
   redeploy remains the escape hatch.

6. **Split implementation from live acceptance.** This change implements selection,
   selective gating, ordering, automatic demo release orchestration, smoke/rollback wiring
   and reporting, and proves them with offline unit and workflow-contract tests. The
   operator seeding of last-deployed state variables from the currently served
   `9e2f542...` API and demo revisions is a configuration prerequisite for enabling
   selection, not a release run. Authorized production selective releases, isolated live
   failure/recovery drills, staging cleanup/retention evidence and operational-readiness
   sign-off are tracked separately as `ops-022-selective-demo-release-live-acceptance`
   (medium priority).

## Risks / Trade-offs

- [Environment variables can drift from real host state] → every successful release job
  writes them from the host's own confirmed result, and a mismatch fails closed at the
  next selection rather than deploying on top of an assumption; reconciliation is a
  reviewed full release.
- [Selectivity weakens a currently dumb-but-safe trigger] → the change is gated on the
  DEP-001 audit, the identity checks in `publish` and on the host are untouched, and a
  manual full release remains documented; the CI check pipeline itself stays
  secret-free and unchanged.
- [Two concurrency groups can interleave an API-only release from one push with a
  demo-only release from another] → the host lock serializes host transactions and each
  component's failure isolation is independent; the interleave is recorded as a known
  limit rather than papered over with a cross-component lock.
- [A skipped release can hide pending changes] → state advances only on confirmed
  success, so a failed or skipped run leaves its range pending and the next selection
  re-detects it — the exact property the first requirement encodes.
- [The live selective path remains operationally unproven until the follow-up] →
  `ops-019` explicitly leaves live evidence to `ops-022`; manual API/demo release paths
  remain available, and the automatic selective path is not declared operationally
  verified until that evidence is recorded.

## Migration Plan

Implementation is enabled only after the operator seeds the component state variables
with the actually deployed revisions (the running API digest's SHA and the demo version
`current` points at; currently `9e2f542...` for both). Offline unit and workflow-contract
tests prove selection, ordering and reporting before merge. The first real selective
releases, including documentation-only/frontend-only/combined coverage and live
failure/recovery evidence, are recorded under
`ops-022-selective-demo-release-live-acceptance`; until then the existing manual API and
demo release paths remain available. Rollback of the orchestration is reverting the
workflow gate to deploy-on-every-push; component rollback stays the existing
per-component paths and never touches the database.

## Open Questions

- The exact audited path sets per component (which shared directories count as API inputs
  versus demo inputs) — fixed by the DEP-001 audit artifact; the selection mechanism does
  not depend on the specific lists.
- Whether the demo smoke gains an authenticated non-paid check beyond the gateway
  rejection — depends on which demo features exist at implementation time and needs no
  spec change either way.
