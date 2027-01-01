# Math Tutor MVP 0.2 — Learner UX / Closed Demo

**Repository:** `ai-researcher-py` · **Track:** Product · **Product version:** 0.2 · **API version:** v1 (unchanged)

**Date:** 2026-12-31 · **Status:** Local learner UX and owner-approved VPS-backed local-frontend acceptance (UX-001–UX-007) complete; hosted release acceptance (UX-008–UX-009) waits for v0.1 closure and a separate approved change · **OpenSpec change:** `feature-039-math-tutor-learner-ux` (archived)

## 1. Release goal

Deliver a friendly, self-explanatory learner experience for the already working one-variable linear equation tutor. A supervised tester should be able to sign into the protected React Demo, choose an exercise, solve it with feedback and AI-assisted explanations, finish, and start another exercise without a developer's help.

The [0.1 status report](../../reports/math-tutor-status-2026-12-30.md) describes a working protected pilot and MT01–19 acceptance passed locally and in the hosted demo. MT20 (deployment/recovery evidence) remains pending. Frontend design, implementation and local testing proceeded while v0.1 DevOps checks remain open; those checks were not a prerequisite for UX-001–007. Close v0.1 independently before the v0.2 hosted release (UX-008). This document records completed local UX work and proposes the remaining hosted release; it does not claim that v0.1 or v0.2 has been released.

The earlier product vision assigned full fraction arithmetic to v0.2. This proposal instead prioritizes learner UX for v0.2. Fraction work and later curriculum expansion remain proposed without a new version assignment; their scope is not removed. The product vision and roadmap now identify this UX-first sequence as locally complete in archived `feature-039`, while hosted release remains gated on v0.1 closure. Do not change CAP identities or Platform Track numbering.

## 2. Scope and boundaries

### Included (P0)

- A learner home/entry screen with a clear primary action, brief instructions and difficulty selection.
- An exercise workspace: initial equation, current accepted equation, one focused step input, clear validation feedback and in-session step history.
- Distinct Hint and Ask Tutor actions; visible loading, limits and model fallback; no answer leakage.
- A completion screen showing success and a next-exercise action; restart with confirmation when discarding active work.
- Responsive desktop/mobile layout, keyboard access, readable math and feedback, basic accessibility. On phones, keep help close to the exercise and place the growing step history after it or behind a clear control.
- Existing protected tester authentication, same-origin gateway, session ownership and security behavior; no new user model.
- Existing selective demo deployment, rollback, protected HTTPS smoke and a concise closed-test handoff.

### Deferred / non-goals

- Platform Identity & Access: shared SSO, Next.js Blog account linking, dedicated platform users, enrollment, account migration, family/teacher roles.
- Durable exercise records, learner profile, cross-device continuity, adaptive recommendations, analytics and long-term progress. Record those under a separate Learning Progress initiative after identity/data decisions. In-session feedback is not durable progress.
- Full fractions/rational final answers, percentages, proportions, new grade levels, payments, voice, avatars, OCR, graphing and native apps.
- A new standalone frontend, Netlify deployment, backend rewrite, database migrations, changes to other modules, provider switch or general model orchestration changes.

## 3. User journey and screen requirements

| Screen / state | What the learner sees | Primary outcome |
|---|---|---|
| Existing protected sign-in / Math Tutor entry | A clear Math Tutor entry after sign-in; existing tester credentials | Access the tutor without a new account registration flow |
| Learner home | Welcome, short instructions, three supported difficulty choices (labels follow actual API values), start button | Start the first exercise without assistance |
| Exercise workspace | Clearly typeset/escaped current equation, original equation, chronological accepted/rejected attempts and tutor feedback for this session, step input, Check step | Submit one equality and understand what happened |
| Help within workspace | Hint action and short question entry; contextual response, pending indicator and safe fallback | Get a nudge/explanation without final answer |
| Completion | Verified success, solved equation as returned/entered; brief positive feedback and Next exercise | Start another exercise or return to selection |
| Recovery | Expired session, connection error, stale response, disabled feature, auth failure or question limit; clear retry/start-over options | Recover safely without guessing the mathematical result |

Use a calm educational layout for grades 5–6, large equation area, readable typography, not a generic chat or admin panel. Russian learner-facing copy is the initial default, consistent with v0.1; keep strings centralized so later localization is inexpensive. Avoid developer vocabulary, trace panels, token counts, costs and raw JSON. Keep feedback semantic, understandable and not dependent on color alone. Mobile browser testing is required; no native mobile app.

The [local HTML prototype](math-tutor-learner-ux-prototype/index.html) is a visual and interaction reference for home, exercise and completion states. It already has responsive breakpoints, but the production phone layout should keep the primary start action easy to reach and place Hint / Ask Tutor before the expanding step history. Check small phones at 320 px, common phones around 390 px, tablet width around 768 px and desktop. The prototype's fixed exercises, client-side verdicts, simulated answers and arbitrary input/question caps are illustrative only; they must not replace the existing backend contract or learner-safety rules. Do not copy its worked example into a live exercise if it reveals a possible next step or answer.

## 4. Integration contract and implementation rules

Reuse the existing React/TypeScript/Vite `demo/` application on the same VPS; preserve `/demo/` base, current sign-in/session flow, build, Nginx routing and protected `/api/demo/` gateway. The current app renders a single Math Tutor page; add a learner home within that flow rather than assuming an existing navigation system. Prefer SPA state or the existing supported routing approach; no unapproved new server deep-link route.

The current [Math Tutor API integration contract](api-contract.md) documents three browser operations: create session at `/api/demo/v1/math-tutor/sessions`, get a snapshot at `/api/demo/v1/math-tutor/sessions/{id}`, and post a step/hint/question at `/api/demo/v1/math-tutor/sessions/{id}/messages`. Reuse the existing client, including revision and session-token semantics. Recheck the deployed API and actual feedback codes, limits, statuses, error envelope and response fields during UX-001; do not make a parallel conflicting contract.

- React is a presentation layer. The backend remains authoritative for accepted equations, correctness, completion, hint levels and question limits. Never calculate answers or validate mathematical equivalence in the client; never display hidden roots or raw provider output.
- Render feedback and student input as safe text; a math rendering dependency is optional only if existing requirements justify it and it can be used without unsafe input interpretation.
- Maintain a bounded in-memory timeline of learner submissions and responses. Distinguish accepted math steps, rejected attempts, hints and model explanations; allow server snapshot to override displayed current equation. No invented backend history; no localStorage persistence of tokens or student activity. Make clear if refresh/logout/expiry loses local history.
- Disable duplicate writes while pending, reconcile ambiguous timeout/revision conflict via existing read operation, then allow an explicit retry. No automatic duplicate billable calls. Keep the last accepted equation on rejection/failure. Clear session state on logout/identity change/new exercise; ignore stale results from a prior session.
- Use existing tester cookie, server-side key injection, token/ownership checks and cross-origin protections. Never embed privileged API keys or secrets in client bundles, logs or URLs. Existing temporary tester access is for invited, supervised testing only; verify expiration/revocation and the access/security constraints in the actual deployment before invitations. If a necessary access control is inadequate, block expanded access and resolve narrowly in an approved change, rather than inventing a new account system.
- Design feature components around the current authenticated API-client boundary. A future identity adapter can provide an authenticated principal without changing the learner workspace. No SSO implementation, new identity table or permanent learner identifier in this release.

Suggested component responsibility (adapt to actual repo conventions): LearnerHome, ExerciseWorkspace, EquationDisplay, StepForm, SessionTimeline, TutorHelp, CompletionPanel, RecoveryState. Keep the same Math Tutor service/client and avoid a second copy of product logic.

## 5. Implementation backlog

All tasks are **Planned**; IDs `UX-001–009` identify this separate product slice and do not replace MATH-001–010 or MT01–20. Estimates are focused engineering hours for a familiar repo with coding-agent assistance; not a calendar deadline.

| ID | Priority | Depends on | Deliverable | Acceptance / exit evidence | Hours |
|---|---|---|---|---|---:|
| UX-001 | P0 | — | Read-only preflight and thin UX design | Record v0.1 release status without gating frontend work; check active OpenSpec slot, actual demo code/API/auth, release workflow and test baseline; sketch home → workspace → completion and recovery states; owner agrees scope | 1–1.5 |
| UX-002 | P0 | UX-001 | Learner entry, home and difficulty chooser | Existing login/session flow works; clear starting action; supported levels only; real API creates exercise; unavailable state works | 1–1.5 |
| UX-003 | P0 | UX-002 | Exercise workspace and step timeline | Show original/current equation and distinct attempts; real step check supports correct/incorrect/unsupported input; no math verdict in client | 2–3 |
| UX-004 | P0 | UX-003 | Hint and Ask Tutor experience | Dedicated contextual actions, pending state, limits, safe explanations/fallback; incorrect input doesn't reset progress; no ready answer | 1–2 |
| UX-005 | P0 | UX-003–004 | Completion, next exercise and session recovery | Server-confirmed solved screen; choose next exercise; confirmation on active restart; clear old state; expiry/409/network/auth recovery | 1–1.5 |
| UX-006 | P0 | UX-002–005 | Responsive UI and accessibility pass | Check 320/390/768 px and desktop: start action reachable, help before growing history on phones, keyboard navigation/focus, visible labels/statuses, readable equations, no horizontal overflow | 1–2 |
| UX-007 | P0 | UX-002–006 | Local regression and UX acceptance | Component/client tests, mocked failures, build, offline existing regressions and local two-tester/session-isolation checks | 1.5–2.5 |
| UX-008 | P0 | UX-007; v0.1 release closure; release approval | Selective deployment and hosted acceptance | Confirm intended selected components, exact demo manifest/SHA, protected HTTPS learner flow and controlled real model path, rollback target and compatibility | 1–1.5 |
| UX-009 | P0 | UX-008 | Tester handoff and product documentation | Short tester instructions, feedback checklist, redacted release evidence, updated roadmap/backlog, canonical OpenSpec archive | 0.5–1 |
| | | | **Total** | | **10–16.5 h** |

Planning scenario: 2–3 focused days at about 5–6 productive hours/day (upper range or interruptions may require a fourth day). Excludes waiting for CI/owner/testers, missing auth or backend dependencies, redesign iterations and later feedback fixes. If existing code already provides part of these tasks, reduce effort after preflight. Do not add P1 polish before the P0 happy path works.

## 6. Acceptance matrix

These UX checks augment, not replace, the v0.1 acceptance suite. Status: NOT_RUN. Record each result with SHA, browser/environment, expected/actual, evidence and PASS/FAIL/NOT_RUN.

| ID | Scenario | Expected |
|---|---|---|
| UX-T01 | Existing authorized tester opens Math Tutor | Clear entry and home; no new registration; unauthorized tester blocked |
| UX-T02 | Choose each supported level and start | Correct create request; returned exercise displayed; loading prevents double create |
| UX-T03 | Submit correct, incorrect and unsupported steps | Server verdict shown accurately; only accepted step changes current equation; history distinguishes outcomes |
| UX-T04 | Request hint and ask a contextual question | Helpful safe response, limit/fallback visible; no final answer or unauthorized calls; no duplicate model request |
| UX-T05 | Complete an exercise | Solved only on server confirmation; next action obvious; terminal session cannot be accidentally mutated |
| UX-T06 | Restart or choose a new exercise | Confirm discarding active session; new session and cleared timeline; late old response ignored |
| UX-T07 | Timeout, stale revision, provider unavailable, expired session, logout | Clear recovery state; read/reconcile before retry; mathematical state not fabricated; stale credentials cleared |
| UX-T08 | Two testers and revoked/unauthorized access | No cross-session access or secret in browser; existing gateway/ownership/security regressions pass |
| UX-T09 | 320/390 px phones, 768 px tablet, desktop and keyboard-only | Start and help actions easy to reach; growing history does not push help away; readable equations without horizontal scrolling; actions labeled, focus visible, status announced appropriately |
| UX-T10 | Build/test existing demo and API regression | Existing Research/Movie/demo behavior unchanged; no API breaking change, no migration by default |
| UX-T11 | Approved hosted release and repeat learner journey | Verified component SHA/manifest, HTTPS login/start/check/hint/question/solve/next exercise, rollback target confirmed; no unsafe production fault injection |
| UX-T12 | Independent supervised tester follows short instructions | Can start, solve or request help, and continue; collect friction points and classify blockers. If no tester available yet, mark usability observation pending separately; don't claim it happened. |

Release readiness requires UX-T01–11 PASS or an explicit owner-approved documented exception that does not waive security or mathematical correctness. UX-T12 is the initial closed-test feedback gate; do not delay handing the ready demo to the first authorized tester merely because that tester has not used it yet. Track tester-reported usability issues as follow-up; any critical safety/correctness/access issue blocks broader testing.

## 7. Sequential OpenSpec plan

The project uses one active OpenSpec change at a time. This workflow rule governs change promotion; it does not make unfinished v0.1 DevOps checks a dependency of frontend development. `feature-039-math-tutor-learner-ux` is archived after completing UX-001–007; `ops-022` live rollback/restore and MT20 evidence passed on 2027-01-01, with archival pending, while `ops-025` and `feature-038` remain pending. Preflight on 2026-12-31 showed that a separate hosted release change is necessary: keeping this change active through UX-008–009 would occupy the single active slot while `ops-022` had to run. This change stopped after local UX-007 and was archived; UX-008–009 are a follow-up proposed after v0.1 closure.

| Order | Change | Tasks | Gate |
|---|---|---|---|
| 0 | Preflight (`feature-039`) | UX-001 | Completed 2026-12-31: baseline, actual API/client/auth and scope recorded; v0.1 release status does not block local UX work |
| 1 | `feature-039-math-tutor-learner-ux` | UX-002–006 | Implemented locally: protected learner home/workspace/timeline/help/completion/recovery, responsive CSS and offline component checks |
| 2 | Same change, local acceptance | UX-007 | Complete: offline component/build/asset/viewport checks, offline Python regressions and owner-approved local-frontend two-tester flow through the hosted VPS gateway (no Ask Tutor/model call, no VPS config/file mutation) |
| 3 | Follow-up hosted release change after v0.1 closure | UX-008–009 | After v0.1 closure: hosted acceptance, deployed demo, handoff and archive |

Use **one narrowly scoped OpenSpec change** for the UX and its release gates unless preflight shows that a separate release change is necessary; preflight here established that exception. For each change, write proposal/design/spec delta/tasks, validate, obtain the required commit approvals, implement, test, verify the release, archive, and commit the archive on the change branch before any approved merge. Preserve existing platform and product specifications; scope any necessary backend fix or CI/CD change as a small explicit dependency, not an implicit rewrite.

CI/CD: reuse existing demo build/test and selective exact-SHA deploy on VPS. Confirm diff selection against last deployed component SHA and whether any shared API files cause both components to deploy. Demo-only changes should select demo only under the documented rules; do not assume production selector behavior without run/manifest evidence. If both selected, preserve API-first sequencing and compatibility. Use existing guarded rollback; do not introduce Netlify or separate infra for this demo.

## 8. Closed testing handoff

Send an approved tester the existing protected demo link and individual valid temporary credentials through the project's authorized private process (not in this file). Include a brief note about the prototype, session-only progress and how to report trouble.

Suggested tester tasks: (1) start a standard exercise, (2) submit a step and interpret feedback, (3) request a hint, (4) ask a short question about the current step, (5) solve, (6) start another exercise, (7) try from a phone. Record task completion, confusing text/control, errors and suggestions. Start with 2–3 explicitly invited supervised testers; collect only necessary, non-sensitive feedback outside the app. No public registration, analytics tracking of children or durable learner history. Confirm the access/security policy before sharing with minors or broader audiences.

## 9. Documentation map and planned updates

Keep this file as the canonical v0.2 UX task list and link to it; do not duplicate open tasks in the roadmap or rewrite archived v0.1 acceptance evidence. The listed paths were checked against the repository on 2026-12-30. An implementation preflight must still verify the then-current code, API contract and release state.

| Existing / proposed file | Recommended update |
|---|---|
| `docs/ROADMAP.md` | Link the proposed v0.2 UX backlog and keep the v0.1 release status accurate; mark v0.2 active only when its OpenSpec change exists. |
| `docs/capabilities/math-tutor/product-vision.md` | Show the proposed UX-first version sequence and separate Identity & Access / Learning Progress decisions; do not assign deferred curriculum work a new version yet. |
| `docs/capabilities/math-tutor/mvp-0.1.md` | Preserve v0.1 scope and actual closure evidence. |
| `docs/capabilities/math-tutor/backlog.md` | Keep the v0.1 task history intact and link this separate v0.2 UX backlog. |
| `docs/capabilities/math-tutor/api-contract.md` | Source of actual consumer contract, examples, errors, session rules; link instead of creating another v1 contract; update only if verification shows factual gaps. |
| `docs/capabilities/math-tutor/mvp-0.2-learner-ux-backlog.md` | This document: scope, UX tasks, acceptance, test handoff and estimate. |
| `docs/capabilities/math-tutor/math-tutor-learner-ux-prototype/index.html` | Visual reference for React implementation; use its responsive direction, not its mock math verdicts, fixed answers or simulated model behavior. |
| `openspec/backlog.md` and `openspec/changes/archive/2026-12-31-feature-039-math-tutor-learner-ux/` | Backlog row is Done; local learner UX and owner-approved VPS-backed local-frontend acceptance (UX-001–UX-007) are complete; only the hosted UX-008–UX-009 follow-up waits for v0.1 closure. |
| Release notes / status report (existing convention) | Record deployed SHAs, tests, known limitations and tester handoff; avoid duplicating backlog. |

The existing capability folder is the document's location; no new hierarchy is needed. The proposed Product Track sequence is **0.1 Linear Equations → 0.2 Learner UX / Closed Demo → later Learning Progress and curriculum expansion**. Identity & Access is a separate design stream, with seamless Next.js Blog integration evaluated independently.

## 10. Definition of Done

- [ ] Before starting the UX change: scope approved and an OpenSpec slot available; v0.1 release checks may still be pending.
- [ ] Before publishing v0.2: v0.1 independently closed with MT20 evidence.
- [ ] Existing backend and protected gateway reused; no new user system or durable learning storage.
- [ ] Learner can navigate, start, solve with checked feedback and ask for help, finish and continue without developer assistance.
- [ ] Core flow and recovery usable on desktop/mobile and via keyboard; no answer/key leakage.
- [ ] UX acceptance and required regressions pass; exact deployed component evidence and compatible rollback target recorded.
- [ ] A protected demo and concise tester instructions are ready for approved testers; initial feedback is collected when testers participate.
- [ ] Roadmap and canonical docs linked; OpenSpec change(s) archived under the existing policy after applicable checks.

**First implementation action:** UX-001 only. Recheck current AGENTS.md, ROADMAP, Math Tutor docs/specs, demo implementation, active change and release evidence. Report the current API-client and tester access behavior, proposed screen layout and minimal changes. Reconcile this proposal with actual code before proceeding. This backlog itself does not change application behavior or deployment.
