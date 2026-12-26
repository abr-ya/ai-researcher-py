# React Demo Manual Release

Status: Active | Change: `ops-018-react-production-release` | Written: 2026-12-25

The manual one-button release of the React demo client. A single
`workflow_dispatch` run builds the client from an exact tested `master` commit,
delivers the sealed archive through the restricted SSH channel, publishes it
under the host release lock, verifies the live result over HTTPS and reports
the requested/served identity. No local build, no Node.js on the VPS, no API
redeploy, no database change.

The pieces, each documented where it lives:

| Piece | Where |
|---|---|
| Sealed artifact (manifest, SHA-256 sidecar) | `ops/react-artifact.py` |
| Restricted delivery channel (account, forced command) | `ops/react-production-trigger.sh`, deployed as `/usr/local/sbin/ai-researcher-react-production-trigger` |
| Staged publication under the host lock | `ops/publish-demo.sh --staged <dir>`, deployed as `/usr/local/sbin/ai-researcher-publish-demo` |
| The workflow itself | `.github/workflows/react-release.yml` |
| Post-switch HTTPS verification | `ops/react-release-verify.py` |
| Demo hosting activation (secret, key snippet, testers) | `docs/ci-cd/deployment.md` §7a |

## 1. Operator prerequisites (one-time)

The restricted channel from `ops-017` already exists on the host: the
`github-react-production` account, its single forced-command
`authorized_keys` entry, the dedicated sudoers drop-in, the local key
`~/.ssh/ai-researcher-react-production` and the staging store
`/opt/ai-researcher-demo/.staging` (`deploy:deploy`, mode `700`). `ops-018`
adds the narrow `publish <sha>` operation, renames the artifact helper and
introduces the root-owned publisher copy. Bring the host up to date:

```bash
# on the VPS, from the clean checkout /opt/ai-researcher at the released master
test -z "$(git status --porcelain)"

# 1. updated trigger: same path, new publish operation
sudo install -o root -g root -m 0755 ops/react-production-trigger.sh \
  /usr/local/sbin/ai-researcher-react-production-trigger

# 2. artifact helper under its current name; remove the renamed copy
sudo install -o root -g root -m 0644 ops/react-artifact.py \
  /usr/local/lib/ai-researcher-react-artifact.py
sudo rm -f /usr/local/lib/ai-researcher-demo-artifact.py

# 3. the root-owned staged publisher copy
sudo install -o root -g root -m 0755 ops/publish-demo.sh \
  /usr/local/sbin/ai-researcher-publish-demo

# 4. the current tracked Nginx site file (serves the public
#    /demo/manifest.json identity); reload only after the key snippet exists (§7a)
sudo cp ops/nginx/ai-researcher.conf /etc/nginx/sites-available/ai-researcher.conf
sudo nginx -t && sudo systemctl reload nginx

# 5. record the installed identities
stat -c '%U:%G %a %n' \
  /usr/local/sbin/ai-researcher-react-production-trigger \
  /usr/local/lib/ai-researcher-react-artifact.py \
  /usr/local/sbin/ai-researcher-publish-demo
sha256sum /usr/local/sbin/ai-researcher-react-production-trigger
```

Then activate demo hosting exactly per `docs/ci-cd/deployment.md` §7a:
`DEMO_SESSION_SECRET` in `.env` (then recreate the API container), the
host-only gateway key snippet, the site file, and testers. Nothing in this
release path provisions testers or secrets itself.

Verify the channel rejects everything it must, with the API credential
untouched:

```bash
# from the machine holding the delivery key
KEY=~/.ssh/ai-researcher-react-production
SSH="ssh -i $KEY -o IdentitiesOnly=yes -o BatchMode=yes \
  -o StrictHostKeyChecking=yes github-react-production@31.187.73.201"

$SSH 'not a request'            # refused (exit 64)
$SSH 'publish abc'              # refused (exit 64)
$SSH 'publish'                  # refused (exit 64)
$SSH "$(printf 'a%.0s' $(seq 1 40)) $(printf 'b%.0s' $(seq 1 64)) 1"
                                  # staged attempt with no archive: rejected by the helper
# the API deploy key and account stay unchanged (§8c baseline):
# /usr/local/sbin/ai-researcher-release-trigger, /etc/sudoers.d/ai-researcher-release-trigger,
# /home/github-deploy/.ssh/authorized_keys
```

## 2. The `react-production` GitHub Environment

Repository Settings → Environments → New environment → `react-production`.
Restrict the deployment branch to `master` and nothing else. It holds exactly:

| Name | Kind | Value |
|---|---|---|
| `DEPLOY_SSH_KEY` | secret | the private key `~/.ssh/ai-researcher-react-production` |
| `DEPLOY_KNOWN_HOSTS` | secret | `ssh-keyscan -t ed25519 31.187.73.201` output, verified against the host |
| `DEPLOY_HOST` | variable | `31.187.73.201` |
| `DEPLOY_USER` | variable | `github-react-production` |
| `DEPLOY_BASE_URL` | variable | `https://31.187.73.201.sslip.io` |

The private key is pasted once and never leaves GitHub or the host; it is not
in the repository. The Environment deliberately holds **no** application
secret — no `DATABASE_URL`, no `API_KEY`, no session secret. The API
`production` Environment and its deploy key remain exactly as they are.

The same key file, not GitHub, is the source for the secret: create the
dedicated key pair on the operator machine once, add the public key to
`/home/github-react-production/.ssh/authorized_keys` with the forced-command
`restrict` line (already in place from `ops-017`), and paste the matching
private key into the Environment secret.

## 3. Running a release

1. Pick a `master` commit whose push-event CI run is green (the workflow
   refuses anything else). The requested SHA must contain `ops/react-artifact.py`;
   older green `master` commits from before the `ops-018` tooling fail in
   **Package React artifact**.
2. GitHub → Actions → **React release** → Run workflow → the full 40-hex SHA.
3. The run packages (`npm ci` / `npm test` / `npm run build` from the exact
   SHA), verifies the sealed archive, delivers it through the restricted
   channel (`<sha> <sha256> <bytes>` on stdin), triggers `publish <sha>`,
   verifies the live site over HTTPS, and writes a run summary.
4. Read the summary: requested and served SHA, the completed stages with UTC
   times and durations, and the final outcome. Success is claimed only when
   the served manifest identity equals the requested SHA.

A failed run never claims success: the summary names the last completed stage
and the recovery path. The API service, its container and the database are
never touched by this release path.

## 4. Verification and rollback

The run verifies itself. Manual spot checks:

```bash
BASE=https://31.187.73.201.sslip.io
curl -s "$BASE/demo/manifest.json"          # source_sha equals the released SHA
curl -sI "$BASE/demo/login/"                # 200, Cache-Control: no-store
curl -s -o /dev/null -w '%{http_code}\n' "$BASE/api/demo/v1/session"
                                           # 401 with the demo session error,
                                           # never 200 and never the API-key error
```

Roll back to any previously published version, on the VPS, without touching
the API or the database:

```bash
ls /opt/ai-researcher-demo/versions
readlink /opt/ai-researcher-demo/current
ops/publish-demo.sh --rollback <full-40-character-git-sha>
```

There is no automatic rollback: a failed verification is a visible failed run,
and the operator decides whether to roll back. The API `release.yml` pipeline
and its `production` Environment are out of scope and unchanged.

## 5. Staging cleanup and retention

Each release leaves `/opt/ai-researcher-demo/.staging/<sha>/` behind. A
staging directory is safe to remove once its SHA is published (or when the
release was abandoned):

```bash
ls /opt/ai-researcher-demo/.staging
rm -rf /opt/ai-researcher-demo/.staging/<sha>   # published or abandoned
```

Published versions under `/opt/ai-researcher-demo/versions/` are immutable and
keep working for open browser sessions (the SPA pins the hashed assets of the
version it loaded). Retention rule: keep the version selected by `current` and
at least the one before it; prune older ones only manually:

```bash
readlink /opt/ai-researcher-demo/current        # never remove this version
ls /opt/ai-researcher-demo/versions
rm -rf /opt/ai-researcher-demo/versions/<old-sha>
```

## 6. Evidence recorded by the acceptance release (task 1.4)

The authorized first release records, in the change's `tasks.md` Verification
section: the requested and served SHA with the stage timings from the run
summary; a rollback to a previous published version with the restored
`current` target; and proof that the API deployment is untouched — the same
running container digest, `/health/ready` answering ready, and the unchanged
database revision — before and after the demo release.

## 7. Automatic selective release (ops-019)

`Publish image` now starts with a `select` job that chooses which components to release
for each verified `master` push:

- **frontend-only** changes in `demo/**` release only the demo client;
- **backend-only** changes in `app/**`, `migrations/**`, `tests/**`, `docker/**`,
  `pyproject.toml` or `uv.lock` release only the API;
- **shared contract or release infrastructure** changes (`app/api/demo/**`,
  `app/schemas/demo.py`, `ops/**`, `.github/**`, or unknown paths) release both, with
  the API first and the demo after it succeeds;
- **documentation-only** changes (`docs/**`, `README.md`, `AGENTS.md`, `openspec/**`)
  release nothing.

### Release state artifacts and seeding

Successful API and demo release jobs upload immutable JSON artifacts named
`release-state-api` (SHA, published digest and UTC recording time) and
`release-state-demo` (SHA and UTC recording time). Failed or skipped jobs upload nothing,
so the previous state remains authoritative and pending changes are never hidden. The
selection job reads the latest non-expired artifact of each name and validates that its
SHA is an ancestor of the verified head; missing, expired, malformed or non-ancestor
state fails closed instead of guessing.

Artifacts are retained for **90 days**. Before enabling the selective workflow on a host
that has no state (or after state expires), an operator seeds the currently deployed
revisions with **Actions → Seed release state** (`workflow_dispatch`): choose `api` or
`demo`, enter the full 40-character `master` SHA that is currently deployed, and enter the
published GHCR digest for `api` (leave it empty for `demo`). The seed workflow verifies
the SHA is on `master`. Manual `ops/deploy.sh` and local `ops/publish-demo.sh` runs do not
upload state artifacts; run the seed workflow after a manual release that should become
the baseline for automatic selection.

The combined release summary job reports the API and demo targets, previous revisions,
outcomes and the API digest separately. If an automatic demo HTTPS verification fails,
the reusable demo workflow invokes the restricted channel's `rollback <full-git-sha>`
operation to restore the previous published demo pointer; the API service and database
are never touched by that rollback.

### Staging cleanup and retention

The manual release section (§5) keeps the same staging cleanup rule for automatic
releases: remove a `/opt/ai-researcher-demo/.staging/<sha>/` directory once its SHA is
published or abandoned. Published versions remain immutable; keep the version selected by
`current` and at least the one before it, and prune older directories manually. Release
state artifacts expire from GitHub Actions after 90 days and their absence is a fail-closed
condition that is fixed by the Seed release state workflow or a reviewed full release.
