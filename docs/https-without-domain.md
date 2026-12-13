# HTTPS without buying a domain

How `ops-001-vps-deployment` serves the API over HTTPS with a real certificate while owning no
domain. Approved: the change artifacts implement exactly this procedure. The steps below are
the runbook's certificate chapter.

## The approach in one paragraph

Use a public DNS name that already encodes the server's address — `31.187.73.201.sslip.io` —
obtain a normal Let's Encrypt certificate for it with `certbot`, and serve HTTPS from the host
Nginx. The tracked site configuration is the final one from the start: port 80 redirects to
HTTPS, port 443 terminates TLS and proxies to the container. Certbot issues and renews the
certificate outside that file (`certonly --standalone` with stop/start hooks), so the file in
the repository and the file on the server never diverge.

The name resolves today:

```text
$ nslookup 31.187.73.201.sslip.io
31.187.73.201.sslip.io  A  31.187.73.201
```

`31-187-73-201.sslip.io` (dashed form) works as well, which matters because a certificate
covers only the exact names it was issued for.

## Why this works

- **The DNS name already exists.** `sslip.io` answers any `<ip>.sslip.io` query with that IP,
  so the certificate authority can resolve our name without us owning a zone.
- **Let's Encrypt validates over plain HTTP on port 80.** `certbot --standalone` binds port 80
  itself for the challenge, so no DNS API credentials are needed and no challenge path has to be
  served by our own configuration.
- **The certificate is real.** Browsers and `curl` trust it exactly as they trust
  `https://example.com`; there is no self-signed warning and no `--insecure` flag.
- **Certbot never edits the tracked file.** The stop/start hooks are stored with the certificate
  lineage, so a renewal repeats the same procedure and the site configuration stays exactly what
  the repository ships.

## Prerequisites

- The VPS answers on port 80 from the internet (provider firewall **and** `ufw`) and on 443 for
  the traffic itself.
- The compose stack publishes the API on `127.0.0.1:8000` and passes `/health/ready`.
- Nothing else listens on 80 while the certificate is issued: Nginx is installed but stopped.
- No CDN or proxy in front of the server: validation and traffic must reach it directly.
- An e-mail address for the certificate account (expiry notices only).

Pick the name once and keep it in the runbook:

```bash
NAME=31.187.73.201.sslip.io
```

## Steps

### 1. Confirm the name resolves to the server

```bash
dig +short "$NAME"          # must print 31.187.73.201
```

### 2. Open the ports

```bash
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw status
```

Open 443 in the provider's firewall too. Verify from the workstation that both ports answer
before asking for a certificate — a closed port is the usual reason validation fails.

### 3. Start the stack and verify it on the loopback interface

The service is checked before anything is exposed. Start it with the temporary key (see the
change's task 3.4) and stay on the server:

```bash
docker compose up -d --build
curl -s http://127.0.0.1:8000/health          # {"status":"ok"}
curl -s http://127.0.0.1:8000/health/ready    # {"status":"ready","database":"connected"}
curl -s -o /dev/null -w '%{http_code}\n' \
  http://127.0.0.1:8000/api/v1/research       # 401
```

Nothing is reachable from outside yet, so the production key has no reason to exist.

### 4. Issue the certificate with Nginx stopped

```bash
sudo apt install -y nginx
# Nothing may be served while the certificate is being issued: the post-hook of certbot
# starts Nginx, and the packaged default site would answer "Welcome to nginx" on a host that
# has no firewall.
sudo rm -f /etc/nginx/sites-enabled/default
sudo systemctl stop nginx
ss -tlnp | grep ':80 ' || echo 'port 80 is free'

sudo snap install --classic certbot
sudo ln -s /snap/bin/certbot /usr/bin/certbot

sudo certbot certonly --standalone -d "$NAME" \
  --pre-hook "systemctl stop nginx" \
  --post-hook "systemctl start nginx" \
  --agree-tos --no-eff-email -m <email>
```

The hooks are what makes renewal unattended: certbot stops Nginx, binds 80, validates, and
starts Nginx again. `--standalone` needs port 80 free, which is why the proxy is installed
before the certificate but not yet serving it.

### 5. Install the tracked site configuration

The repository ships the final file, including the port-80 redirect and the port-443 TLS block;
certbot does not write it. Copy it exactly:

```bash
sudo cp ops/nginx/ai-researcher.conf /etc/nginx/sites-available/ai-researcher.conf
sudo ln -sf /etc/nginx/sites-available/ai-researcher.conf /etc/nginx/sites-enabled/ai-researcher.conf
sudo nginx -t
sudo systemctl start nginx
```

`nginx -t` must pass now that the certificate files exist. If it fails with a missing
`ssl_certificate`, the certificate step did not complete — fix that instead of editing the file.

### 6. Verify the deployed endpoint

```bash
curl -s -o /dev/null -w '%{http_code}\n' "https://$NAME/health"              # 200
curl -s "https://$NAME/health/ready"                                        # {"status":"ready","database":"connected"}
curl -s -o /dev/null -w '%{http_code}\n' "https://$NAME/api/v1/research"    # 401 without the key
curl -s -o /dev/null -w '%{http_code}\n' "http://$NAME/health"              # 301 to https
```

Check the certificate itself once:

```bash
openssl s_client -connect "$NAME:443" -servername "$NAME" </dev/null 2>/dev/null \
  | openssl x509 -noout -issuer -subject -dates
```

The issuer must be `Let's Encrypt`, the subject must carry the name, and the dates must be in
the future.

### 7. Confirm automatic renewal

```bash
systemctl list-timers | grep certbot
sudo certbot renew --dry-run
```

The dry run exercises the stop/start hooks, which is the part that usually breaks. Expect a few
seconds without Nginx during each real renewal, roughly every 60 days.

### 8. Put the production key in place

Only now does the real key enter the environment:

```bash
# edit /opt/ai-researcher/.env: replace API_KEY with the production value
docker compose up -d

curl -s -o /dev/null -w '%{http_code}\n' -H "X-API-Key: <temporary key>" "https://$NAME/api/v1/research"   # 401
curl -s -o /dev/null -w '%{http_code}\n' -H "X-API-Key: <production key>" "https://$NAME/api/v1/research"  # 200
```

If a production key ever answered over plain HTTP (an accident during provisioning, not the
documented flow), replace it the same way and treat the old value as exposed.

### 9. Record the result

Write the commands and their answers into the change's verification section, and keep the
certificate inspection and the renewal dry run in `docs/manual-testing-backlog.md`, because no
test suite can perform them.

## Alternatives considered

| Option | Why not now |
|---|---|
| **Own domain** (`research-api.example.com`) | The best long-term answer, but it needs a purchase and a DNS record; do it when the name becomes part of the product. The steps above do not change, only `NAME` and the certificate paths. |
| **Let's Encrypt IP certificates** | Serve `https://31.187.73.201` directly, but the certificates are short-lived (days, not months) and the API is still maturing; the renewal cadence is not worth it yet. |
| **Cloudflare Tunnel / ngrok** | Hides the server behind a third party in the request path and adds an account, a daemon and a dependency — more moving parts than a certificate. |
| **`certbot --nginx`** | Let certbot rewrite the site file: convenient, but the server copy then diverges from the tracked one, and re-copying it during a release drops TLS until certbot runs again. |
| **Self-signed certificate** | Browsers and clients reject it; it would only move the problem. |

## Limits of this approach

- The name is bound to the address: changing the VPS IP means a new name and a new certificate.
- The DNS answer comes from a third party (`sslip.io`). If that service died, the name would
  stop resolving, although existing connections and the certificate would stay valid.
- The name is not a brand address and is not suitable for production marketing; it is a
  legitimate way to satisfy a stage criterion and to encrypt traffic.
- Let's Encrypt allows five duplicate certificates per week for one name set; re-running certbot
  in a loop will hit that limit.
- Renewal stops Nginx for a few seconds. Nothing alerts on an expiring certificate: the timer
  and the dry run are the guard at this stage.

## Rollback

Order matters: disable the site before deleting the certificate, so Nginx never reloads a
configuration that points at removed files.

```bash
sudo rm -f /etc/nginx/sites-enabled/ai-researcher.conf
sudo systemctl stop nginx
sudo certbot delete --cert-name "$NAME"
```

The host stays provisioned, the container is untouched, and the database keeps whatever the
service wrote. To serve plain HTTP again for debugging, run the container on the loopback
interface and tunnel to it over SSH instead of publishing a cleartext port.
