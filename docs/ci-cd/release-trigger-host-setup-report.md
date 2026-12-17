# Release trigger host setup report (ops-011 stage 2)

Date: 2026-12-17 (UTC)

Scope: SSH side of `ops-011-auto-deployment` stage 2 — tasks 2.1 and 2.2, plus host-key
verification used by task 2.3. The GitHub `production` Environment still has to be configured
manually (see the last section). No private key, public key, secret, `.env` value, token or
password is included in this report; replace every `<...>` placeholder.

Tested on the Ubuntu 24.04 VPS from `deployment.md`, with the existing operator key for
`deploy` and the tracked `ops/release-trigger.sh` from commit `e81982f`. The installed wrapper
had SHA-256 `a9c0a964ac4da7776c4b32e8560679d5bb5c1ef3fd488ab5a4fd7d3241739184`.

Conventions used below:

```bash
VPS_HOST=<vps-ip-or-dns>
OPERATOR_KEY=~/.ssh/ai-researcher-vps      # existing operator key for deploy
TRIGGER_KEY=~/.ssh/ai-researcher-release-trigger
REPO=/opt/ai-researcher                    # deploy-owned checkout
```

The steps require the operator account (`deploy` here) to have sudo for installation. The
new `github-deploy` account receives no sudo, Docker, repository or interactive rights; the
only privileged command it can run is the single root-owned wrapper.

## 1. Baseline before changes

Capture the values that must not change while testing rejections:

```bash
ssh -i "$OPERATOR_KEY" deploy@"$VPS_HOST" '
  sudo sshd -T | grep -E "^(passwordauthentication|permitrootlogin|allowusers)" | sort
  git -C /opt/ai-researcher rev-parse HEAD
  git -C /opt/ai-researcher status --porcelain
  sha256sum /opt/ai-researcher/.deploy/release-state.json
  docker inspect --format "{{.Image}} {{.Config.Image}} {{.State.StartedAt}}" ai-researcher-api-1
  docker exec ai-researcher-api-1 alembic current 2>&1 | tail -1
  curl -fsS http://127.0.0.1:8000/health/ready
'
```

On this host the baseline showed:

- `PasswordAuthentication yes`, `PermitRootLogin yes`, no `AllowUsers` line;
- checkout `master` at its deployed commit, with only an untracked old smoke report;
- `release-state.json` present, current container on a digest release, database migration
  revision `20261210_0001 (head)`, readiness `{"status":"ready","database":"connected"}`;
- no `github-deploy` account and no `/usr/local/sbin/ai-researcher-release-trigger` yet.

The old untracked smoke report would make the wrapper's clean-checkout gate fail before the
tracked `.gitignore` rule from `ops-011` reaches `master`. On the VPS this was handled with a
local, non-tracked exclude line; after `ops-011` is merged the committed `.gitignore` rule
provides the same ignore:

```bash
ssh -i "$OPERATOR_KEY" deploy@"$VPS_HOST" '
  grep -qxF "ops/smoke-report-*.txt" /opt/ai-researcher/.git/info/exclude ||
    echo "ops/smoke-report-*.txt" >> /opt/ai-researcher/.git/info/exclude
  git -C /opt/ai-researcher status --porcelain   # must be empty
'
```

Do not remove the report; it stays in the checkout and is ignored.

## 2. Generate the dedicated SSH key (operator workstation)

Generate a separate key only for this trigger. It has no passphrase because GitHub Actions
uses it non-interactively; protect the private file and store it only in the GitHub
`production` Environment secret.

```bash
ssh-keygen -t ed25519 -C "ai-researcher-release-trigger" \
  -f ~/.ssh/ai-researcher-release-trigger -N ""
chmod 600 ~/.ssh/ai-researcher-release-trigger
chmod 644 ~/.ssh/ai-researcher-release-trigger.pub
ssh-keygen -lf ~/.ssh/ai-researcher-release-trigger.pub
```

The public key is installed on the VPS; the private key is uploaded to GitHub in the last
section and never copied to the VPS or the repository.

## 3. Install the root-owned wrapper

The wrapper is tracked in `ops/release-trigger.sh` and written outside the deploy-owned
checkout. Before `ops-011` is merged to `master`, copy the file from the change branch
checkout; after merge the same file is in `/opt/ai-researcher/ops/release-trigger.sh`.

```bash
scp -i "$OPERATOR_KEY" ops/release-trigger.sh \
  deploy@"$VPS_HOST":/tmp/ai-researcher-release-trigger

ssh -i "$OPERATOR_KEY" deploy@"$VPS_HOST" '
  sudo install -o root -g root -m 0755 /tmp/ai-researcher-release-trigger \
    /usr/local/sbin/ai-researcher-release-trigger
  rm -f /tmp/ai-researcher-release-trigger
  stat -c "%U:%G %a %n" /usr/local/sbin/ai-researcher-release-trigger
  sha256sum /usr/local/sbin/ai-researcher-release-trigger
'
sha256sum ops/release-trigger.sh
```

Expected: `root:root 755`, with the two SHA-256 values identical.

## 4. Create the dedicated account

```bash
ssh -i "$OPERATOR_KEY" deploy@"$VPS_HOST" '
  if ! id github-deploy >/dev/null 2>&1; then
    sudo adduser --disabled-password --gecos "" github-deploy
  fi
  if id -nG github-deploy | tr " " "\n" | grep -qx users; then
    sudo deluser github-deploy users >/dev/null
  fi
  id github-deploy
'
```

On Ubuntu 24.04 `adduser` creates `/home/github-deploy` (`github-deploy:github-deploy 750`)
and by default adds the user to the shared `users` group; that group was removed here so the
account remains in only its own group (`github-deploy`). It is not in `sudo`, `docker` or any
other privileged group, and has no password.

## 5. Install the forced-command authorized key

Build the single `authorized_keys` line from the dedicated public key. `restrict` disables
PTY, port/agent/X11 forwarding and user-rc; the forced command is the only thing sshd runs
for this key:

```bash
{
  printf '%s ' 'restrict,command="/usr/bin/sudo -n /usr/local/sbin/ai-researcher-release-trigger"'
  cat ~/.ssh/ai-researcher-release-trigger.pub
} > /tmp/ai-researcher-github-deploy-authorized-keys

scp -i "$OPERATOR_KEY" /tmp/ai-researcher-github-deploy-authorized-keys \
  deploy@"$VPS_HOST":/tmp/ai-researcher-github-deploy-authorized-keys
rm -f /tmp/ai-researcher-github-deploy-authorized-keys

ssh -i "$OPERATOR_KEY" deploy@"$VPS_HOST" '
  sudo install -d -m 700 -o github-deploy -g github-deploy /home/github-deploy/.ssh
  sudo install -o github-deploy -g github-deploy -m 600 \
    /tmp/ai-researcher-github-deploy-authorized-keys \
    /home/github-deploy/.ssh/authorized_keys
  rm -f /tmp/ai-researcher-github-deploy-authorized-keys
  sudo stat -c "%U:%G %a %n" /home/github-deploy /home/github-deploy/.ssh \
    /home/github-deploy/.ssh/authorized_keys
  sudo wc -l /home/github-deploy/.ssh/authorized_keys
  sudo grep -c "^restrict,command=\"/usr/bin/sudo -n /usr/local/sbin/ai-researcher-release-trigger\" ssh-ed25519 " \
    /home/github-deploy/.ssh/authorized_keys
'
```

Expected: home `750`, `.ssh` `700`, `authorized_keys` `600`, one line, and the line matches
the `restrict,command=...` pattern.

## 6. Install the narrow sudoers rule

Create a two-line sudoers drop-in, validate it with `visudo` before installing, and keep the
same `0440` root ownership:

```bash
cat > /tmp/ai-researcher-release-trigger.sudoers <<'EOF'
Defaults:github-deploy env_keep += "SSH_ORIGINAL_COMMAND"
github-deploy ALL=(root) NOPASSWD: /usr/local/sbin/ai-researcher-release-trigger
EOF

scp -i "$OPERATOR_KEY" /tmp/ai-researcher-release-trigger.sudoers \
  deploy@"$VPS_HOST":/tmp/ai-researcher-release-trigger.sudoers
rm -f /tmp/ai-researcher-release-trigger.sudoers

ssh -i "$OPERATOR_KEY" deploy@"$VPS_HOST" '
  sudo visudo -cf /tmp/ai-researcher-release-trigger.sudoers
  sudo install -o root -g root -m 0440 \
    /tmp/ai-researcher-release-trigger.sudoers \
    /etc/sudoers.d/ai-researcher-release-trigger
  rm -f /tmp/ai-researcher-release-trigger.sudoers
  sudo visudo -cf /etc/sudoers.d/ai-researcher-release-trigger
  sudo -l -U github-deploy
  stat -c "%U:%G %a %n" /etc/sudoers.d/ai-researcher-release-trigger
'
```

Expected from `sudo -l -U github-deploy`:

```text
Defaults entries include: env_keep+=SSH_ORIGINAL_COMMAND
User github-deploy may run the following commands:
    (root) NOPASSWD: /usr/local/sbin/ai-researcher-release-trigger
```

The wrapper takes no process arguments and validates `SSH_ORIGINAL_COMMAND` as untrusted
text; `env_keep` is only there for sudo to pass that one value through. Full `sudo visudo -c`
also parsed every file successfully.

## 7. Verify host key and build the verified known_hosts value

Verify the ed25519 host key over the already trusted operator connection, then compare its
fingerprint with an independent public-key source and with the existing `known_hosts` entry.
Do not rely on unauthenticated `ssh-keyscan` alone.

```bash
# trusted operator connection
ssh -i "$OPERATOR_KEY" deploy@"$VPS_HOST" '
  ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
  cat /etc/ssh/ssh_host_ed25519_key.pub
'

# independent comparison; both fingerprints must match the trusted output
ssh-keyscan -t ed25519 "$VPS_HOST" 2>/dev/null | ssh-keygen -lf -
ssh-keygen -F "$VPS_HOST" -f ~/.ssh/known_hosts | ssh-keygen -lf -

# build the line for the GitHub production Environment secret DEPLOY_KNOWN_HOSTS
ssh -i "$OPERATOR_KEY" deploy@"$VPS_HOST" 'cat /etc/ssh/ssh_host_ed25519_key.pub' |
  awk -v host="$VPS_HOST" '{print host " " $1 " " $2}' > /tmp/ai-researcher-known-hosts
ssh-keygen -lf /tmp/ai-researcher-known-hosts
```

On this host all sources matched the same ed25519 fingerprint and the verified line was saved
locally for the GitHub Environment; the key/fingerprint values are intentionally omitted from
this report. Use the verified file path in the SSH options below.

## 8. Rejection and handshake checks (task 2.2)

Run these from the operator workstation with the dedicated key and the verified known_hosts
file. All commands below are rejections or fail-closed checks; none may reach `ops/deploy.sh`
or change production. In particular, do **not** send the current `master` SHA with a real
digest during `ops-011`: until this branch is merged, `/opt/ai-researcher` on `master` still
contains the previous `ops/deploy.sh`. A syntactically valid **stale** SHA proves the whole
key → forced command → sudo → wrapper → `deploy` handoff while stopping before release.

Common SSH options:

```bash
SSH_COMMON=(
  -i ~/.ssh/ai-researcher-release-trigger
  -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=10
  -o StrictHostKeyChecking=yes
  -o UserKnownHostsFile=/tmp/ai-researcher-known-hosts
  -o GlobalKnownHostsFile=/dev/null
)
ZERO40=$(printf '0%.0s' $(seq 1 40))
ZERO64=$(printf '0%.0s' $(seq 1 64))
DIGEST="ghcr.io/abr-ya/ai-researcher-py@sha256:$ZERO64"
STALE_SHA="$(ssh -i "$OPERATOR_KEY" deploy@"$VPS_HOST" \
  'git -C /opt/ai-researcher rev-list --max-parents=0 HEAD | head -1')"
```

Observed results:

| Case | Command/argument | Exit | Output / effect |
|---|---|---:|---|
| No command (interactive attempt) | `ssh "${SSH_COMMON[@]}" -n github-deploy@"$VPS_HOST"` | 64 | `release-trigger: refused: no release request was supplied` |
| PTY requested | same with `-tt -n` | 255 | `PTY allocation request failed on channel 0` |
| Arbitrary command | remote command `id; echo not-allowed` | 64 | `release-trigger: refused: expected exactly '<40-hex master commit sha> <project ghcr digest>' as two tokens`; no `id` output |
| Tag instead of digest | `"$ZERO40 ghcr.io/abr-ya/ai-researcher-py:latest"` | 64 | same refusal |
| Another project | `"$ZERO40 ghcr.io/someone-else/ai-researcher-py@sha256:$ZERO64"` | 64 | same refusal |
| Extra argument | `"$ZERO40 $DIGEST extra"` | 64 | same refusal |
| Port forwarding | `ssh "${SSH_COMMON[@]}" -N -R 127.0.0.1:19999:127.0.0.1:8000 -o ExitOnForwardFailure=yes github-deploy@"$VPS_HOST"` | 255 | `Error: remote port forwarding failed for listen port 19999` |
| Stale SHA with valid-format digest | `"$STALE_SHA $DIGEST"` | 1 | `release-trigger: FAILED: stale request: origin master is at <current-head>, not <stale>; nothing was changed` (a read-only `git fetch` updated only the remote-tracking ref) |

The stale case returned from the wrapper's `deploy` phase before any pull, migration or
Compose switch. The test command used the root commit of the checkout as the stale SHA, not
the current `master` SHA.

After every rejection, the baseline invariants were rechecked and were unchanged:

- `git -C /opt/ai-researcher rev-parse HEAD` stayed at the deployed commit; `git status
  --porcelain` stayed empty;
- `release-state.json` retained the same SHA-256;
- the running container kept the same image ID, configured digest and `StartedAt` timestamp;
- `docker exec ai-researcher-api-1 alembic current` stayed at `20261210_0001 (head)`;
- `/health/ready` stayed `{"status":"ready","database":"connected"}`;
- `sudo sshd -T` reported the same `PasswordAuthentication` and `PermitRootLogin` values and
  still no `AllowUsers`; no SSH config, firewall or listening ports were changed (only 80,
  443 and loopback 8000 remained).

## 9. GitHub `production` Environment (task 2.3 — still manual)

Configure this in the repository's GitHub UI (or with an operator token):

1. Settings → Environments → create `production`.
2. Deployment branches and tags: restrict to the selected branch `master` only (no tags).
3. Add environment secret `DEPLOY_SSH_KEY` = contents of the dedicated private key
   `~/.ssh/ai-researcher-release-trigger` generated in step 2.
4. Add environment secret `DEPLOY_KNOWN_HOSTS` = the single verified known_hosts line produced
   in step 7 (`<vps-host> ssh-ed25519 <host-key>`).
5. Add environment variable `DEPLOY_HOST` = `<vps-host>`.
6. Add environment variable `DEPLOY_USER` = `github-deploy`.
7. Confirm there are no repository-level copies of these deploy secrets, and that CI and the
   image publication job do not declare `environment: production`. The deployment job added
   in stage 3 will be the only job allowed to reference this Environment.

Do not paste the private key into chat, the repository or the VPS. On the workstation used
for this setup, the ready values for steps 3–4 are in
`~/.ssh/ai-researcher-release-trigger` and the verified known_hosts file path recorded during
step 7.

## 10. Rollback of the host configuration

If the trigger must be removed completely, run on the VPS with the operator key:

```bash
ssh -i "$OPERATOR_KEY" deploy@"$VPS_HOST" '
  sudo rm -f /etc/sudoers.d/ai-researcher-release-trigger
  sudo rm -f /usr/local/sbin/ai-researcher-release-trigger
  sudo rm -f /home/github-deploy/.ssh/authorized_keys
  if id github-deploy >/dev/null 2>&1; then
    sudo deluser --remove-home github-deploy
  fi
'
```

Also delete the `DEPLOY_SSH_KEY` and `DEPLOY_KNOWN_HOSTS` secrets from the GitHub
`production` Environment and remove the local `~/.ssh/ai-researcher-release-trigger` key pair
when it is no longer needed. The old smoke-report ignore line in
`/opt/ai-researcher/.git/info/exclude` is local metadata and can stay; after `ops-011` is
merged the tracked `.gitignore` covers the same pattern.
