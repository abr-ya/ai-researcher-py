# Tasks

Coarse DEP-level breakdown per `docs/ci-cd/automatic-demo-deployment-backlog.md`.
Each task is detailed into implementation and verification steps at apply time
(`openspec instructions apply`), when the DEP-001 audit has produced the actual
workflow/host facts it depends on.

## 1. Audit and packaging (DEP-001, DEP-002)

- [x] 1.1 Audit the actual workflow and host semantics and record the affected build
  inputs, release state, compatibility rules and the selection matrix that
  `ops-019` will build on; verify the audit artifact answers every "verify before
  changing" note in the plan document
- [x] 1.2 Build and package the demo artifact at the exact tested SHA with manifest and
  checksum, and verify the workflow consumes the artifact without rebuilding and refuses
  an archive without provenance

## 2. Restricted delivery (DEP-003)

- [x] 2.1 Implement the dedicated forced-command delivery channel with its own account
  and key, and verify it rejects arbitrary commands, client-chosen paths, oversized or
  malformed archives, traversal entries, symlinks/hardlinks/special files, and any
  SHA/checksum mismatch, while the API deploy key stays unchanged

## 3. Host publication (DEP-004)

- [x] 3.1 Add the staged mode to `ops/publish-demo.sh` (lock, immutable versions,
  atomic switch, idempotent retry, conflict failure, previous version retained) and
  verify it on disposable infrastructure without requiring a checkout or Node.js on the
  host

## Verification

- `1.1` (2026-12-24): `docs/ci-cd/demo-deployment-audit.md` records the live/repository
  audit, corrected build inputs, release state, compatibility rules and selection matrix.
- `1.2` (2026-12-24):
  - `python3` tests for the artifact packer/verifier: `tests/test_demo_artifact.py`;
  - workflow contract tests: `tests/test_demo_release_workflow.py` and
    `tests/test_ci_workflow.py`;
  - `uv run pytest --noconftest tests/test_demo_artifact.py
    tests/test_demo_release_workflow.py tests/test_ci_workflow.py -q` - `30 passed`;
  - `uv run ruff check .` - passed;
  - `python3 ops/demo-artifact.py pack/verify` tests confirm the exact-SHA manifest,
    deterministic archive and `.sha256` sidecar; verification rejects missing,
    malformed, tampered, traversal, absolute-path and symlink archive content;
  - workflow contract confirms the package job checks the exact full SHA is on
    `origin/master` with a successful push-event CI run, builds with `npm ci`/`npm test`/
    `npm run build`, uploads the sealed artifact, and the verify job downloads and verifies
    it without Node/npm rebuilding.
- `2.1` (2026-12-24):
  - tracked forced-command wrapper `ops/react-production-trigger.sh`, installed as
    root-owned `/usr/local/sbin/ai-researcher-react-production-trigger` (`root:root 755`,
    SHA-256 `18425ed66808d29f293b763b0130c7447c657abe8cad5be6f77799436b97fb7e`),
    with the root-owned helper `/usr/local/lib/ai-researcher-demo-artifact.py`
    (`root:root 644`);
  - dedicated account `github-react-production` (only its own group; no sudo/docker),
    single `authorized_keys` entry with `restrict` and
    `command="/usr/bin/sudo -n /usr/local/sbin/ai-researcher-react-production-trigger"`,
    dedicated sudoers drop-in and dedicated local key
    `~/.ssh/ai-researcher-react-production`; the future GitHub Environment is
    `react-production`;
  - staging store `/opt/ai-researcher-demo` (`deploy:deploy 755`) with
    `.staging` (`700`) owned by `deploy`; no live tree or API path touched;
  - real host checks with the dedicated key: arbitrary command refused (`64`), malformed
    request refused (`64`), port forwarding refused (`255`), checksum mismatch rejected,
    traversal archive rejected, symlink archive rejected; rejections left no staging
    directory; valid archive staged under `/opt/ai-researcher-demo/.staging/<sha>/` with
    `index.html`, `assets/app.js`, `manifest.json`; the test staging directory was then
    removed and `.staging` left empty;
  - local automated checks: `uv run pytest --noconftest
    tests/test_react_production_trigger.py tests/test_demo_artifact.py
    tests/test_demo_release_workflow.py tests/test_ci_workflow.py -q` (73 passed) and
    `uv run ruff check .`;
  - API deploy key unchanged: `/usr/local/sbin/ai-researcher-release-trigger`,
    `/etc/sudoers.d/ai-researcher-release-trigger`, `/home/github-deploy/.ssh/authorized_keys`
    and `github-deploy` groups matched the pre-change baseline; `sshd -T` unchanged.
- `3.1` (2026-12-24): PR CI (`Checks` and `Demo client`) succeeded on Linux; the log
  showed `tests/test_demo_artifact.py` 12 passed, `tests/test_demo_hosting.py` 20
  passed (including all staged-publication, lock, idempotency, conflict and rollback
  cases), `tests/test_demo_release_workflow.py` 4 passed, and the remaining demo/Python
  tests passed without failures or skips. `git diff --check`, Ruff and
  `openspec validate --strict` passed locally.

## Workflow follow-up

- Archive this change after tasks 1–3 are verified on Linux/CI. The manual
  `workflow_dispatch` delivery/publish wiring, `react-production` Environment,
  post-switch HTTPS verification/reporting, operator documentation and authorized real
  release evidence are tracked in `ops-018-react-production-release`.
- `ops-019-selective-demo-release` builds its selection on the DEP-001 audit artifact and
  on the manual release path delivered by `ops-018`.
