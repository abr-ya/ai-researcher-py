# HTTPS without buying a domain

How `ops-001-vps-deployment` can close the acceptance criterion "the API is reachable over
HTTPS" (`docs/MVP_0.1.md` §16 item 13) without a domain purchase, a DNS account or a
third-party tunnel. This document is the proposal; the change artifacts are updated once the
approach is approved.

## The approach in one paragraph

Use a public DNS name that already encodes the server's address — `31.187.73.201.sslip.io` —
obtain a normal Let's Encrypt certificate for it with `certbot` on the host Nginx, and then
serve only HTTPS: port 80 keeps answering solely to redirect to 443 and to renew the
certificate. Nothing is bought, no DNS record is created by hand, no extra service sits in
front of the API, and the certificate is the same one any domain would get.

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
- **Let's Encrypt validates over plain HTTP on port 80.** The deployment plan already opens
  port 80 for the reverse proxy, and `certbot` places the challenge file there
  automatically (`HTTP-01`), so no DNS API credentials are needed.
- **The certificate is real.** Browsers and `curl` trust it exactly as they trust
  `https://example.com`; there is no self-signed warning and no `--insecure` flag.
- **The host Nginx is already where TLS belongs.** Certbot adds the `443` server block and the
  redirect to the same site file that `ops/nginx/ai-researcher.conf` ships, so the change stays
  inside the plan already agreed for `ops-001`.

## Prerequisites

- The VPS answers on ports 80 and 443 from the internet (provider firewall **and** `ufw`).
- The compose stack publishes the API on `127.0.0.1:8000` and passes `/health/ready`.
- Nginx is installed on the host (step 4.1 of the change) and nothing else listens on 80/443.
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

If it prints nothing, the DNS service is unreachable from the machine; stop here.

### 2. Open the ports

```bash
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw status
```

Open 443 in the provider's firewall too. Verify from the workstation that both ports answer
before asking for a certificate — a closed port is the usual reason validation fails.

### 3. Point Nginx at the container and check the plain-HTTP answer

The site config gets the name and the usual proxy headers:

```nginx
server {
    listen 80;
    listen [::]:80;
    server_name 31.187.73.201.sslip.io;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

```bash
sudo nginx -t && sudo systemctl reload nginx
curl -s "http://$NAME/health"     # {"status":"ok"}
```

Do not add `$http_x_api_key` to any log format: the header must never be written down.

### 4. Issue the certificate and turn on the redirect

```bash
sudo snap install --classic certbot
sudo ln -s /snap/bin/certbot /usr/bin/certbot

sudo certbot --nginx -d "$NAME" --redirect --agree-tos --no-eff-email -m <email>
```

`--redirect` rewrites the port-80 block into a `301` to HTTPS, which is what stops the API key
from travelling in clear text. Certbot keeps its own `443` block and the renewal timer; the
tracked config in `ops/nginx/` stays the source of the pre-certificate state.

### 5. Verify the deployed endpoint

```bash
curl -s -o /dev/null -w '%{http_code}\n' "https://$NAME/health"              # 200
curl -s "https://$NAME/health/ready"                                        # {"status":"ready","database":"connected"}
curl -s -o /dev/null -w '%{http_code}\n' "https://$NAME/api/v1/research"    # 401 without the key
curl -s -H "X-API-Key: <key>" "https://$NAME/api/v1/research"               # 200 with the key
curl -s -o /dev/null -w '%{http_code}\n' "http://$NAME/health"              # 301 to https
```

Check the certificate itself once:

```bash
openssl s_client -connect "$NAME:443" -servername "$NAME" </dev/null 2>/dev/null \
  | openssl x509 -noout -issuer -subject -dates
```

The issuer must be `Let's Encrypt`, the subject must carry the name, and the dates must be in
the future.

### 6. Confirm automatic renewal

```bash
systemctl list-timers | grep certbot
sudo certbot renew --dry-run
```

The timer is what keeps the endpoint working after 90 days; the dry run proves the renewal
path before it matters.

### 7. Rotate the key if it ever travelled over plain HTTP

If the service answered on port 80 with the production key before the redirect was in place,
treat that key as exposed:

```bash
openssl rand -hex 32                       # new value
# edit DATABASE_URL-safe .env: replace API_KEY with the new value
docker compose up -d
curl -s -o /dev/null -w '%{http_code}\n' -H "X-API-Key: <old key>" "https://$NAME/api/v1/research"   # 401
curl -s -o /dev/null -w '%{http_code}\n' -H "X-API-Key: <new key>" "https://$NAME/api/v1/research"   # 200
```

If the redirect is installed before the first request with the real key, no rotation is needed.

### 8. Record the result

Write the commands and their answers into the change's verification section, and put the
certificate check into `docs/manual-testing-backlog.md`, because no test suite can perform it.

## What changes in the `ops-001` artifacts

- The `production-deployment` delta drops the "plain HTTP until TLS lands" requirement and
  gains one for HTTPS with the redirect; the scenarios name `https://<name>` instead of
  `http://<ip>`.
- The design's first decision gains TLS termination on the same host Nginx; the split into
  `ops-002-https-domain` disappears from the proposal and the backlog.
- `AGENTS.md` §1 and §11 keep describing the real state: the public API is HTTPS only.
- The acceptance criterion §16.13 is met by this change, not by a follow-up.

## Alternatives considered

| Option | Why not now |
|---|---|
| **Own domain** (`research-api.example.com`) | The best long-term answer, but it needs a purchase and a DNS record; do it when the name becomes part of the product. The steps above do not change, only `NAME`. |
| **Let's Encrypt IP certificates** | Serve `https://31.187.73.201` directly, but the certificates are short-lived (days, not months) and the API is still maturing; the renewal cadence is not worth it yet. |
| **Cloudflare Tunnel / ngrok** | Hides the server behind a third party in the request path and adds an account, a daemon and a dependency — more moving parts than a certificate. |
| **Self-signed certificate** | Browsers and clients reject it; it would only move the problem. |

## Limits of this approach

- The name is bound to the address: changing the VPS IP means a new name and a new
  certificate.
- The DNS answer comes from a third party (`sslip.io`). If that service died, the name would
  stop resolving, although existing connections and the certificate would stay valid.
- The name is not a brand address and is not suitable for production marketing; it is a
  legitimate way to satisfy a stage criterion and to encrypt traffic.
- Let's Encrypt allows five duplicate certificates per week for one name set; re-running
  certbot in a loop will hit that limit.

## Rollback

```bash
sudo certbot --nginx -d "$NAME" --delete
```

That removes the certificate, the `443` block and the redirect, leaving the plain-HTTP site
that `ops/nginx/ai-researcher.conf` describes; then `sudo nginx -t && sudo systemctl reload
nginx`. The database and the container are untouched.
