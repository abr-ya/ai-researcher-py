# Design

## Context

The automatic release pipeline is fully built and already live: the merge of `ops-011`
(`c5ed814`, PR #20, pushed 2026-12-18) ran CI (run `50372380498`, success in 59 s), published
the image (run `50372563826`, publish job 19:33:35–19:33:55 UTC) and deployed it (deploy job
`155403365010`, success 19:34:03–19:34:48 UTC). The `deploy` job's own gates already assert the
essentials before it can report success: the host `HOST_RELEASE_RESULT` record must carry the
requested digest, a `success`/`already-current` result, and — for `success` — an external HTTPS
smoke completion time. So the release has, by construction, passed identity and smoke checks.
What is missing is the human verification of that evidence, the recorded per-stage baseline,
and the runbook/spec text that makes the automatic path the normal production route.

The operator's authenticated view (Actions run summary of run `50372563826`) holds the values the
unauthenticated API cannot give: exact digest, build and registry-push seconds, VPS pull seconds
and cache status, smoke seconds, and the CI-created-to-verified-production duration. The
unauthenticated API already gives the stage timestamps used as the frame
(CI created 19:32:21Z, deploy finished 19:34:48Z, ≈147 s end to end).

## Goals / Non-Goals

Goals: verify the first automatic release from both the GitHub side (run data, gates) and the
production side (running image, live smoke); record the delivery baseline durably; confirm the
exclusions; update the runbook and the spec.

Non-Goals (design-level): no pipeline or script changes — the workflow, `ops/deploy.sh` and
their tests are input evidence, not edit targets; no repeatability comparison or recovery
drills (`ops-013`); no new monitoring or alerting — per the timing convention, thresholds are
chosen only after several real releases.

## Decisions

1. **Verify from the already-produced release, do not trigger a new one.** The merge push
   `c5ed814` is a real, eligible, fully gated automatic release; using it avoids an artificial
   push to `master` just to generate evidence. Alternative rejected: pushing an empty commit to
   force a fresh run — it would pollute `master` history and deploy a release with no change.
   If the recorded evidence turns out incomplete, the next natural `master` push supplies it
   instead.
2. **Evidence splits into API-visible facts and operator-authenticated values.** Stage
   timestamps, conclusions and job list come from the public GitHub API and are reproducible;
   digest and per-stage seconds come from the run summary the operator reads in the browser.
   The runbook records the summary values with the run link, so the numbers stay traceable.
   Alternative rejected: relying only on API timestamps — it lacks digest, pull and smoke
   detail the baseline requires.
3. **Exclusions are confirmed mechanically, not by simulation.** The contract tests added with
   `ops-011` (`tests/test_release_workflow.py`, `tests/test_release_trigger.py`,
   `tests/test_ci_workflow.py`) assert that pull-request and failed-CI runs cannot reach the
   deployment credential or start deployment; re-running them is the repeatable half. The live
   half is workflow evidence: PR #20's pull-request CI run produced no publish/deploy run, and
   only push-triggered CI runs are followed by `Publish image` runs. Alternative rejected:
   crafting a deliberately failing `master` push to observe a live exclusion — it would deploy
   nothing but spends a CI run and creates noise for no extra guarantee the tests do not
   already give.
4. **The baseline lives in the runbook §8d next to the path it measures**, following the
   manual-release precedent of §8b. The change artifact keeps a verification section with the
   raw values; the runbook keeps the durable baseline table with SHA, digest and UTC timestamps
   per the timing convention in `docs/ci-cd/auto-deploy-backlog.md`.

## Risks / Trade-offs

- [The deploy job's 45 s duration is fast; the VPS pull may have reused cached layers] → the
  recorded baseline notes the pull cache status from the host record, so later releases compare
  like with like.
- [The merge-push release deployed a docs-only change; its timings may not represent a
  code-heavy release] → the baseline records the commit nature; `ops-013` compares the next
  natural release against it.
- [An operator cannot re-read step summaries for expired log retention (90 days default)] →
  the values are copied into the runbook and change artifacts at verification time, which is
  the durable record the timing convention asks for.

## Migration Plan

No production change is made by this change's own work. If verification reveals the live
release actually failed or left production on the old digest, the existing guarded recovery
rules apply and this change blocks on fixing that first.

## Open Questions

None material to the plan. The exact digest and per-stage seconds are unknown until the
operator reads the run summary — a task input, not a design decision.
