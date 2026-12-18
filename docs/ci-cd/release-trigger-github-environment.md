# GitHub `production` Environment setup (ops-011 stage 2)

This checklist is the manual GitHub side of `ops-011-auto-deployment` task 2.3. It pairs with
[`release-trigger-host-setup-report.md`](release-trigger-host-setup-report.md), which covers
the VPS account, wrapper, key and host-key verification. All host-specific values are masked
below; replace `<...>` placeholders with values from the target host.

Do not store application secrets, `.env` values, the operator SSH key or passwords in GitHub.
The `production` Environment holds only the dedicated release-trigger credential and
connection metadata.

## 1. Create the Environment

Open the repository settings:

`https://github.com/<OWNER>/<REPO>/settings/environments`

1. Select **New environment**.
2. Name it `production`.
3. Select **Configure environment**.

Use the name `production`: the design, tasks and the future deployment workflow expect
`environment: production`. A custom name such as `prod_<host>` would require coordinated
changes to `design.md`, `tasks.md`, the runbook and workflow tests; do not use one silently.

Reviewers and wait timers are not required; automatic deployment should proceed without a
manual approval gate.

## 2. Restrict deployment to `master`

In the Environment page, under **Deployment branches and tags**:

1. Select **Selected branches and tags** (not All branches).
2. Select **Add deployment branch rule**.
3. Enter the branch name pattern `master`.
4. Save the rule; do not add tag rules.

Only the `master` branch rule should remain.

## 3. Add Environment secrets

Under **Environment secrets**, select **Add secret**:

| Secret name | Value |
|---|---|
| `DEPLOY_SSH_KEY` | Complete private key generated for the release trigger, including its opening and closing key-format header lines |
| `DEPLOY_KNOWN_HOSTS` | Verified single-line host-key entry: `<VPS_HOST> ssh-ed25519 <HOST_PUBLIC_KEY>` |

The known_hosts value must be copied from the verified file produced by the host-key check in
the companion report; do not rebuild it from an unauthenticated scan alone. Both values are
hidden by GitHub after saving.

On the operator workstation (PowerShell, adjust paths if needed), copy each value to the
clipboard without printing it:

```powershell
# Dedicated private key generated in the companion report
Get-Content -Raw "$HOME\.ssh\ai-researcher-release-trigger" | Set-Clipboard
```

Paste into `DEPLOY_SSH_KEY`, then clear the clipboard:

```powershell
Set-Clipboard -Value $null
```

```powershell
# Verified known_hosts file generated in the companion report
Get-Content -Raw "$env:TEMP\ai-researcher-known-hosts" | Set-Clipboard
```

Paste into `DEPLOY_KNOWN_HOSTS`, then clear the clipboard again.

## 4. Add Environment variables

Under **Environment variables**, select **Add variable**:

| Variable name | Value |
|---|---|
| `DEPLOY_HOST` | `<VPS_HOST>` |
| `DEPLOY_USER` | `github-deploy` |

## 5. Confirm secrecy boundaries

Go to:

`Settings → Secrets and variables → Actions`

Confirm that:

- `DEPLOY_SSH_KEY` and `DEPLOY_KNOWN_HOSTS` exist only as **Environment secrets** of
  `production`, not as repository-level secrets;
- `DEPLOY_HOST` and `DEPLOY_USER` are Environment variables;
- `.github/workflows/ci.yml` does not reference the `production` Environment or deployment
  secrets;
- in `.github/workflows/release.yml`, the image-publication job does not reference the
  `production` Environment or deployment secrets, and the `deploy` job is the only job that
  declares `environment: production`; it reads `DEPLOY_SSH_KEY` and `DEPLOY_KNOWN_HOSTS`
  from the Environment and `DEPLOY_HOST` / `DEPLOY_USER` from Environment variables.

No secret, private key, public key, real IP address or workstation path belongs in this file
or in repository history.

## Result checklist

- [ ] Environment `production` exists.
- [ ] Deployment branches restricted to selected branch `master` only.
- [ ] Environment secret `DEPLOY_SSH_KEY` saved.
- [ ] Environment secret `DEPLOY_KNOWN_HOSTS` saved.
- [ ] Environment variable `DEPLOY_HOST` saved with the masked host value.
- [ ] Environment variable `DEPLOY_USER` saved as `github-deploy`.
- [ ] No `DEPLOY_*` secret exists at repository level.
- [ ] CI and publication jobs do not reference the `production` Environment.
- [ ] The `deploy` job in `release.yml` is the only job using `environment: production` and
      fails closed when a required Environment secret or variable is missing.

## Revocation

To disable the automation from GitHub, delete the `DEPLOY_SSH_KEY` and `DEPLOY_KNOWN_HOSTS`
secrets from the `production` Environment and remove the `production` Environment if it is no
longer needed. Host-side removal is covered in the companion report.
