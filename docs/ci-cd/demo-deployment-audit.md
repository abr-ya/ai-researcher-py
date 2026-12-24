# Demo Deployment Audit (DEP-001)

Status: Complete | Change: `ops-017-automatic-demo-deployment` | Audited: 2026-12-24

This is the authoritative correction of the baseline recorded in
`docs/ci-cd/automatic-demo-deployment-backlog.md` §"Baseline and scope" (the 2026-12-23
architecture note was written without inspecting the scripts and workflows). Everything below
was read from the repository at `master` `701e841` or observed live on GitHub/VPS on
2026-12-24; §8 records the host-side answers gathered the same day, so the audit contains
no unconfirmed facts.

## 1. Baseline claims vs. actual

| Claim in the plan baseline | Actual (verified) |
|---|---|
| "CI already tests/builds `demo/`" | Confirmed. `ci.yml` has a separate `demo-client` job (`npm ci`, `npm test`, `npm run build` in `demo/`, Node 24, no secrets, no service container). The Python `checks` job never touches `demo/`. |
| "API release uses verified SHA/digest, restricted SSH and a host release lock" | Confirmed. `release.yml` publishes only the head SHA of a successful `push`-event CI run on `master` (same-repository check included); the `deploy` job SSHes as `$DEPLOY_USER` with a `production`-Environment key to `/usr/local/sbin/ai-researcher-release-trigger`, which accepts exactly `<40-hex sha> <ghcr digest>`, re-execs as `deploy` and takes `/opt/ai-researcher/.deploy/lock` (`flock`) around checkout update + `ops/deploy.sh`. |
| "`ops/publish-demo.sh` publishes immutable SHA directories and atomically switches `current`" | Confirmed, with one correction: the script takes **no lock of any kind** today. It refuses to overwrite an existing `versions/<sha>/`, requires a *clean checkout at HEAD* and an existing `demo/dist/index.html`, writes `manifest.json` (source SHA + UTC time), `chmod 755/644`, `chown -R deploy:deploy` and atomically renames the `current` symlink (`ln -s` + `mv -Tf`). Rollback (`--rollback <sha>`) only repoints `current` to an existing version. |
| "delivery is manual" | Confirmed, and worse than stated: the documented path (deployment.md §"Building, publishing") is build on the operator's workstation → `rsync demo/dist` into the VPS checkout → run `ops/publish-demo.sh` there. The workstation is a required part of the release and the delivered bits have no provenance to the tested commit. |

## 2. Current release workflow semantics (what `ops-018` must not silently change)

Source: `.github/workflows/ci.yml`, `.github/workflows/release.yml`,
`tests/test_ci_workflow.py`, live run history (GitHub API, 2026-12-24).

- **Trigger chain.** CI runs on every push to `master` and every PR against it, with
  `concurrency: ci-<ref>, cancel-in-progress: true`. `release.yml` is a `workflow_run`
  listener on CI completion; its jobs additionally require `event == 'push'`,
  `head_branch == 'master'`, same repository, and (deploy job) a successful publish with a
  digest. **A PR-event CI completion creates a release run whose jobs are skipped** —
  observed live: run `50667403389` (skipped) for SHA `2749a2236d`.
- **Every successful `push`-CI on `master` releases the API — including documentation-only
  pushes.** Observed live: docs-only commits `97b3edd`, `5336b10`, `d582a66`, `5dc6d09`,
  `ff4c4f8`, `ae90795` all built and published an image and ran the deploy job. There is no
  path filtering anywhere today.
- **Only the head SHA of a push is ever tested and released.** CI runs once per push at its
  head; a push carrying several commits to `master` would produce exactly one CI run and one
  release at the head — intermediate commits are never verified. No multi-commit push to
  `master` occurred in the audited window (2026-12-16 … 12-23; all direct pushes were
  single-commit, everything else arrived via single merge commits), so this is structural
  fact from the event model, not yet a live observation.
- **Duplicate release runs for one SHA are possible.** A re-run of a CI run fires
  `workflow_run` again. Observed: SHA `2749a2236d` has a skipped release run (2026-12-20
  19:07) and a *successful* one (2026-12-21 04:22) — the publish job's "refuse to replace an
  existing SHA tag" gate is the only protection against a re-publish; `concurrency` groups
  are per-SHA (`publish-<sha>`), so two runs for *different* SHAs can race to the `deploy`
  job's `production` group, where `cancel-in-progress: false` serializes but does not
  stale-reject. **There is no stale-release rejection today** — `ops-018` DEP-005 must add
  it; today a slow release for an older SHA can deploy after a newer one.
- **Failed CI ⇒ no release.** If the push CI fails, the release jobs' `if` fails and
  nothing publishes. The commit then stays undeployed until another push or a CI re-run.
- **CI remains the only gate.** No branch protection / required-check state is readable
  without authenticated access (§8, item 6). `tests/test_ci_workflow.py` pins the CI
  contract: secret-free, read-only, non-deploying, pinned action versions; any workflow
  added beside it must deploy only through the existing environment-scoped patterns.
- **The three most recent releases (2026-12-23) failed in the `deploy` job**
  (`c7865b5`, `ae90795`, `701e841`): `publish` succeeded each time (image is in GHCR under
  the SHA tag), `Deploy to production` failed with `Failed stage: migration` (run summary,
  2026-12-24), the report step ran. Production therefore still runs the image of `2a8ef4b`
  (2026-12-22 18:46, the last successful release). **Root cause: the schema-compatibility
  gate, not a malfunction.** `c7865b5` carries the first schema change since the automatic
  path went live — migration `20261222_0001` (`demo_testers`); the production database is
  at `20261210_0001`, an old container is running, and the automatic path never passes
  `--rollback-compatible` (by design, `ops/deploy.sh` §migration gate +
  `docs/ci-cd/deployment.md` §8d), so every release for these SHAs refuses to migrate and
  fails at that stage. Recovery is the documented one-time manual release: prove on the
  Neon `dev` branch that the currently served image works with the new schema, then run
  `ops/deploy.sh --rollback-compatible <digest>` once on the host; afterwards the schema is
  at head and the automatic path resumes (`already-at-head`). The live API answers
  `/health` = `{"status":"ok"}`.
- **Recovery completed 2026-12-24 19:22 UTC** (operator, on the host): the dev proof passed
  (the previously served image `280684b9…` served `/health/ready` = 200 and a research list
  against the `dev` branch at head `20261222_0001`), then
  `ops/deploy.sh --rollback-compatible 'ghcr.io/…@sha256:9ecea358…'` released `701e841`:
  migration applied (8.6 s), readiness + health (7.8 s), release smoke 12/12 (6.6 s),
  retention freed disk (2522 → 2991 MB free), the previous digest retained for rollback.
  Production now serves `701e841` = `master` head; the automatic path resumes on the next
  `master` push (`already-at-head`, no flag needed). Post-release live checks: `/health/ready`
  = ready/connected; `/api/demo/v1/session` = 401 (the demo API routes exist in the new
  image); `/demo/login/` = 404 (demo static hosting still not activated on the host, §8).

## 3. Demo hosting facts (repo + live)

- The production Nginx site (`ops/nginx/ai-researcher.conf`) already carries the demo
  locations: `/demo/login/`, `^~ /demo/assets/` (alias into
  `/opt/ai-researcher-demo/current/assets/`), cookie-gated `/demo/` and `/demo/index.html`,
  404 for other `/demo/` paths, and the same-origin `/api/demo/` gateway that injects the
  host-only `X-API-Key` from a root-owned snippet and overrides any client-sent value.
- **The demo is not yet activated on the production host**: live checks on 2026-12-24
  return `404` for `https://31.187.73.201.sslip.io/demo/login/` and for
  `/api/demo/v1/session`. Consistent with: the last deployed image (`2a8ef4b`) predates the
  demo session API (merged in `c7865b5`, PR #36 — undeployed because of the §2 failures),
  and the demo Nginx locations / key snippet / `DEMO_SESSION_SECRET` / testers are host-side
  activation steps that have not been performed yet.
- Demo store layout (script + runbook): `/opt/ai-researcher-demo/versions/<full-sha>/`
  (immutable, manifest.json inside) and `/opt/ai-researcher-demo/current` (symlink).
  Publication never touches the API container, Compose or the database.
- The client build is self-contained: `demo/src` imports only npm dependencies and relative
  modules — nothing from outside `demo/`. Production build uses the `/demo/` base path and
  hashed assets (`vite.config.ts`), so an open browser session pins the hashed assets of
  the version it loaded; versions must never be pruned while sessions may be open
  (retention: keep at least the previous version).

## 4. Affected build inputs (the corrected selection basis for `ops-018`)

| Component | Build/deploy inputs (a commit touching these "affects" the component) |
|---|---|
| Demo | `demo/**` — sources, `package.json`, `package-lock.json`, `vite.config.ts`, tsconfig, `index.html`, tests. Nothing outside `demo/` is a build input (verified: no cross-tree imports). The CI `demo-client` job and the demo publication scripts/workflow are its pipeline. |
| API | `app/**`, `migrations/**`, `tests/**`, `pyproject.toml`, `uv.lock`, `docker/**`, `ops/deploy.sh`, `ops/release-trigger.sh`, `ops/smoke-test.sh`, `ops/demo-testers.sh`, `.github/workflows/ci.yml` (Python job contract), `.github/workflows/release.yml`. |
| Shared contract | `app/api/demo/**` + `app/schemas/demo.py` + the demo client's expectations (cookie name, session routes, JSON shapes), `ops/nginx/ai-researcher.conf` (gateway + locations). A change here affects the API build *and* demo compatibility — the plan's rule "path filters alone cannot guarantee compatibility" applies to exactly this row. |
| Release infrastructure | `.github/workflows/*`, `ops/*` — evaluate per component; both if the shared host release path is touched. |
| Documentation only | `docs/**`, `README.md`, `AGENTS.md`, `openspec/**` outside active change code — deploy nothing (today they deploy the API; see §2). |

Selection matrix for `ops-018` (DEP-005) — unchanged from the plan document except that
"Documentation only" is confirmed to be a *change* from current behavior, not a
preservation: today every docs-only `master` push builds and deploys the API image.

## 5. Release state today (where "last deployed" lives)

- **API**: host state in `/opt/ai-researcher/.deploy/` (git-ignored):
  `release-state.json` (in-progress/completed records with target digest, stages,
  timestamps), `lock` (the host release lock), `deploy-log.jsonl`. GitHub holds no
  machine-readable deployed-state record — only the run history. GHCR carries immutable
  per-SHA tags. The last *successful* automatic release: `2a8ef4b` 2026-12-22.
- **Demo**: host state is the store itself — `/opt/ai-researcher-demo/versions/` and the
  `current` symlink (its `manifest.json` names the served SHA). No lock, no state file, no
  GitHub-side record (publication is manual, from the operator's workstation).
- Neither component records "last deployed SHA" in a place `ops-018` can read from GitHub;
  DEP-005 will need a per-component state source (host state file or workflow artifact) —
  to be designed there, not here.

## 6. Manual redeploy / recovery paths available today

- API: manual digest release from the host (`ops/deploy.sh 'ghcr.io/…@sha256:<digest>'`,
  deployment.md §8) and the emergency source-built Compose route; CI re-run on the host SHA
  re-triggers the automatic path. No workflow_dispatch exists for the API.
- Demo: `ops/publish-demo.sh` from a clean checkout at HEAD on the host (requires the
  operator to place `demo/dist` there), `--rollback <sha>` to repoint `current`. No remote
  trigger of any kind.
- Frontend-only rollback provably never touches the API container or the database (the
  script only writes inside `/opt/ai-researcher-demo`).

## 7. DEP-001 acceptance mapping

| Acceptance item (plan §Backlog) | Status |
|---|---|
| Document actual build inputs | §4, verified against imports and both workflows. |
| Document release state | §5. |
| Document compatibility rules | §3–§4 (shared-contract row, hashed assets, gateway). |
| Document the selection matrix | §4 (with the docs-only correction). |
| Test multi-commit pushes | Structural semantics documented (§2); no live instance in the window — first live multi-commit push should be observed during `ops-018` implementation. |
| Test failed prior releases | Live evidence recorded (§2): PR-event failures, the skipped duplicate, and the three current `deploy`-job failures. |
| Test docs-only and manual redeploy | Docs-only live evidence: six docs-only commits each released the API (§2). Manual redeploy paths documented (§6). |

## 8. Open items requiring host / authenticated access (operator)

1. ~~Root cause of the three failed `deploy` jobs (2026-12-23)~~ **Resolved 2026-12-24**:
   the schema-compatibility gate (`Failed stage: migration`, see §2) — an expected stop,
   not an incident. The one-time manual `--rollback-compatible` release was performed after
   the dev proof; production serves `701e841` and the automatic path has resumed.
2. **Answered 2026-12-24 (host, read-only SSH): the demo store does not exist.**
   `/opt/ai-researcher-demo/` is absent — no `versions/`, no `current`, never created.
   Combined with items 3–4 this confirms the demo has never been published or activated
   on the host: the store, the Nginx locations, the key snippet, the session secret and
   the testers all remain to be created as the documented operator activation.
3. **Answered 2026-12-24 (host + live): the demo is not activated on the host at all.**
   `/etc/nginx/snippets/ai-researcher-demo-key.conf` does not exist; a live
   `POST /api/demo/v1/session` returns the *API-key* error contract
   (`401 {"error":{"code":"unauthorized","message":"Invalid or missing API key"}}`),
   proving the `/api/demo/` gateway is not installed — the app's global `X-API-Key`
   check rejects browser clients that the gateway was designed to serve; `/demo/login/`
   returns `404` (the demo static locations are not serving). The host Nginx site file
   predates the repo version with the demo locations (the repo
   `ops/nginx/ai-researcher.conf` carries them). Activation = documented operator task
   (deployment.md §demo): install the current site file, create the key snippet, set
   `DEMO_SESSION_SECRET`, provision testers.
4. **Answered 2026-12-24 (host): `DEMO_SESSION_SECRET` is not set in the production
   `.env` (no matching line), and no demo testers exist** (`demo_testers list` prints
   only the header). With the secret empty, every `/api/demo/*` route would answer
   `503` once the gateway lets requests through — the secret must be set as part of
   activation.
5. **Answered 2026-12-24 (host):** `/usr/sbin/runuser` present (root-owned),
   GNU tar 1.35, 3.0 GB free on `/` — the forced-command delivery channel's OS
   prerequisites hold.
6. Branch protection on `master`: is CI a required status check? (Needs authenticated
   GitHub access or the repository settings UI.)

Once items 1–5 are confirmed on the host, this section shrinks to their answers and the
audit is complete; `ops-018` builds its DEP-005 selection on §4–§5.
