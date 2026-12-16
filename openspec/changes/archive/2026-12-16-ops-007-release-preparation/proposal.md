# Proposal

## Why

The release is manual today: SSH, `git pull --ff-only`, a build on the 1-vCPU VPS
(~61 s), `docker compose up -d --build`, smoke. It works, but it puts the operator in
the loop of every release, and MVP 0.2 — LLM integration, the `research_runs`
migration, a higher release frequency — makes that loop the bottleneck. The roadmap
(`docs/ci-cd/auto-deploy-roadmap.md`, combination A+C selected on 2026-12-15) wants
merge → CI → GHCR → SSH → pull by digest → smoke. Before any of that is built, the
rules the automation must obey have to be explicit and enforced: the only normative
statement about deployment today is "deployment stays a separate, explicitly requested
operation" (`continuous-integration` spec), a sentence the automation will invalidate,
and the roadmap's fact base already went stale (`ops-003` is recorded as "not started"
there; it is Done).

## What Changes

- **Audit.** The release infrastructure is audited and recorded: repository facts
  (workflow, image build, compose, smoke gate) and VPS facts (disk, versions, running
  image, SSH posture), plus a correction of the stale facts in
  `docs/ci-cd/auto-deploy-roadmap.md` §5.
- **Release design (ADR).** The owner-ratified decisions are recorded in `design.md`:
  public GHCR, short downtime accepted, SHA tag + immutable digest identity,
  dev-first expand/contract migrations, rollback only on schema compatibility,
  atomic on-disk release state, and a forced-command SSH model for the later
  automation change. The three open choices (GHCR visibility, downtime, SSH model)
  were ratified by the owner on 2026-12-15.
- **CI/CD contract.** The `continuous-integration` spec is modified so the check
  pipeline (CI) and a future release workflow (CD) are distinct: the check pipeline
  never deploys; a deployment workflow may start only after a successful check run of
  the exact `master` push, never from a pull request. `tests/test_ci_workflow.py` is
  extended to enforce that contract for any workflow that appears beside `ci.yml`
  — vacuously today, binding from `ops-008` on — and `AGENTS.md` states the rule.

### Out of scope

- `release.yml`, GHCR publishing, `compose.prod.yml`, `ops/deploy.sh`, any SSH or
  server change — those are `ops-008`…`ops-011` in `docs/ci-cd/auto-deploy-backlog.md`.
- Any production change: the VPS is touched only by read-only audit commands.
- Zero-downtime or blue-green deploys (roadmap §7 excludes them).

## Capabilities

### Modified Capabilities

- `continuous-integration`: the "does not deploy" requirement is rewritten to
  distinguish CI from CD and to state the gate any deployment workflow must satisfy.

## Impact

- **Layer:** ci, deploy, docs.
- **Files:** `openspec/changes/ops-007-release-preparation/` (this change),
  `tests/test_ci_workflow.py`, `AGENTS.md`, `docs/ci-cd/auto-deploy-roadmap.md`
  (stale §5 facts). The spec update lands in `openspec/specs/` at archive time.
- **Risk:** low — documentation, a spec delta and tests that hold vacuously until the
  first deployment workflow exists. No production change.
