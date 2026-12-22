# Architecture and Movie Research: Coordination Plan

**Status:** Proposed; no branch, worktree, OpenSpec change, or implementation is created by this plan. The audit step (2) was executed as `research-004-movie-research-architecture-audit` (2026-12-20): see [audit.md](audit.md) and [ADR 0002](../adr/0002-movie-research-integration.md), whose H2 `GO WITH DEPENDENCIES` was accepted by the owner on 2026-12-20.

**Prepared:** 2026-12-19

## Decision context

The [product roadmap](../ROADMAP.md) defines a completed MVP 0.1 and planned MVP 0.2, MVP 0.3, and MVP 0.4 stages for the general Research Agent. [Movie Research v0.1](../capabilities/movie-research/cap-001-movie-research-v0.1-backlog.md) is the approved first Product Track MVP. The local React foundation is proposed next, followed by a fast closed Math Tutor v0.1 demo; English Tutor remains later in the Product Track. The two tracks use independent version numbers; CAP-001 need not wait for all of Platform MVP 0.3. The [architecture audit backlog](architecture-audit-backlog.md) defines the evidence needed before choosing an integration. The [deployment completion report](../reports/automatic-deployment-completion-2026-12-19.md) documents the current release path.

The repository currently permits **one active OpenSpec change at a time**. The original idea of two simultaneous implementation changes and two agent worktrees conflicts with [AGENTS.md](../../AGENTS.md) and the [OpenSpec workflow](../openspec-workflow.md). Parallel reading, fixture design, and review are possible, but any promoted change follows the one-change rule. A different concurrency policy requires an explicit update to those governing documents first.

## Sequence and handoffs

| Step | Work | Gate |
|---|---|---|
| 1. Baseline | Check `master`, `openspec list`, current specs, roadmap, API contract, and test environment. Record a full base SHA. | No conflicting active change; proposed work has a valid backlog ID. |
| 2. Audit | Promote and execute the seven PLAT tasks as one read-only architecture audit. | H1 identifies confirmed extension points and protected shared files. |
| 3. Integration decision | Finish the audit report and ADR. Confirm the selected `POST /api/v1/movie-research` route, settle auth, provider/tool boundaries, configuration, and shared dependencies. The ADR carries **draft** request/response examples only; the normative spec delta and its archive happen in the later product change, so no unimplemented endpoint ever enters `openspec/specs/`. | H2 is `GO`, `GO WITH DEPENDENCIES`, or `HOLD`, with reasons and owner review. |
| 4. Dependencies | If H2 requires a shared platform change, plan and finish it as its own OpenSpec change, then archive it. | Existing Research, health, error, and release contracts remain verified. |
| 5. Product | After H2 and the specific required dependencies, promote CAP-001 work with a repository backlog ID and spec deltas. Execute its [MOV tasks](../capabilities/movie-research/cap-001-movie-research-v0.1-backlog.md) in one active change if that scope remains change-sized. | Each slice has test evidence; the public contract is approved before implementation. |
| 6. Release | Follow the [deployment runbook](../ci-cd/deployment.md) and accepted OpenSpec workflow. | Verified SHA/digest, readiness, external smoke, and separate CAP acceptance evidence. |

The audit may send H1 as soon as the relevant code and API boundaries are verified. H1 supports planning and isolated mock fixtures; H2 governs integration. A `HOLD` decision blocks shared integration. `GO WITH DEPENDENCIES` allows independent planning while the named prerequisite change is completed. This plan does not assert that Platform MVP 0.2 is implemented; CAP-001 can proceed before full Platform MVP 0.3 when its actual dependencies are ready.

## Boundaries for implementation

- Preserve the published Research and health endpoints and the [error contract](../api-contract.md). CAP-001 uses the separate `POST /api/v1/movie-research` route; its request/response contract still needs OpenSpec. Do not add `{capability, query}` to the existing `POST /api/v1/research` body or create a general `/api/v1/movie/` resource for v0.1.
- Keep the API/service/repository responsibilities fixed by [AGENTS.md](../../AGENTS.md). An audit may consider modularization but cannot approve a new package layout by itself.
- Product-specific prompts and TMDB adapters belong to the eventual product change. Shared provider, tool-loop, trace, or database mechanisms require evidence and an explicit owner; do not build a general framework speculatively.
- Use mock providers and disposable PostgreSQL for deterministic CI. Live LLM/TMDB checks need a dev credential and a bounded budget. Record `NOT_RUN` rather than claiming success when unavailable.
- Keep application secrets on the VPS and deployment credentials in their existing GitHub Environment boundary. Never commit tokens, raw prompts, or sensitive trace payloads.
- Commits, merges, and releases follow user approval and the project workflow. Do not treat a green local slice as a production release.

## Product checkpoints

The [CAP backlog](../capabilities/movie-research/cap-001-movie-research-v0.1-backlog.md) owns detailed tasks and test cases. Its intended checkpoints are: M0 contract and fixtures; M1/M2 isolated movie data tools; M3 HTTP plus one tool; M4 model-selected tool calls and grounded answers; M5 trace, usage, and cost; M6 regression and remote acceptance. These are proposed acceptance stages, not work already performed. If H2 finds the full CAP scope too large for one change, split the backlog **before** promotion while retaining one active change at a time.

## Handoff record

For each handoff, record the base/tested SHA, paths and tests inspected, confirmed facts, unknowns, required decisions, owners, and `PASS`/`FAIL`/`NOT_RUN`. Record API changes in OpenSpec, not solely in this plan. Do not copy uncommitted files between worktrees or edit another contributor's changes. Worktrees are optional implementation isolation after a change is approved; if used, the branch name must match its OpenSpec ID exactly.
