# Docker Installation

This guide installs Docker so that a developer can run the disposable test database of
`docker/compose.test.yml`, and later build the service image of `feature-008` and the
deployment stack of `ops-001`. It covers Linux Mint 21 and Windows 10/11.

Docker is not needed to run the service: the development database stays in Neon. It is needed
to run the test database exactly as CI will, without touching any configured production
database.

The credentials that appear below belong to the disposable local container declared in
`docker/compose.test.yml`. They are test values, not secrets. Never put a real `DATABASE_URL`,
API key or password in a compose file, a Dockerfile or this repository.

## Linux Mint 21

Mint 21 is based on Ubuntu 22.04 (`jammy`). Two installation paths work; choose one.

### Option A — distribution packages

Everything needed is available in the Mint repositories:

```bash
sudo apt-get update
sudo apt-get install -y docker.io docker-compose-v2 docker-buildx
sudo systemctl enable --now docker
```

### Option B — the official Docker repository

Use this path for the newest engine and Compose plugin. Mint reports `virginia` as its own
codename, but the Docker repository needs the Ubuntu base codename, which is `jammy`:

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
  -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc

echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] \
https://download.docker.com/linux/ubuntu \
$(. /etc/os-release && echo "$UBUNTU_CODENAME") stable" \
  | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
```

### Let the user run Docker without sudo

```bash
sudo usermod -aG docker "$USER"
newgrp docker          # or log out and back in
```

Membership in the `docker` group is effectively root access. That is acceptable on a
development machine; do not grant it on a shared server.

### Verify

```bash
docker version
docker compose version
docker run --rm hello-world
```

### Verified installation — Linux Mint 21.3 (2026-12-12)

The distribution packages of Option A were installed on Linux Mint 21.3. Both checks passed;
the host name is masked:

```console
user@user-****:~$ docker run --rm hello-world
Unable to find image 'hello-world:latest' locally
latest: Pulling from library/hello-world
4f55086f7dd0: Pulling fs layer
Digest: sha256:8c1bdbe92e92a6c632bd8ece95b3547a40c7607df1e44fd91f649a030a4abdd1
Status: Downloaded newer image for hello-world:latest

Hello from Docker!
This message shows that your installation appears to be working correctly.

user@user-****:~$ docker compose version
Docker Compose version 2.40.3+ds1-0ubuntu1~22.04.1
```

`Hello from Docker!` means the client reached the daemon, pulled the image and started a
container. A Compose version beginning with `2.` is the plugin form this guide uses; the old
`docker-compose` binary is not required.

## Windows 10 and 11

### Prerequisites

- Windows 10 64-bit (21H2 or newer) or Windows 11.
- Virtualization enabled in the BIOS/UEFI.
- WSL 2, which is the recommended backend:

```powershell
wsl --install
wsl --update
wsl --set-default-version 2
```

Restart the machine after the first command if Windows asks for it. Docker Desktop uses WSL 2;
Hyper-V is not required and is not available on Windows Home.

### Install Docker Desktop

With `winget`:

```powershell
winget install -e --id Docker.DockerDesktop
```

Or download the installer from <https://www.docker.com/products/docker-desktop/>.

After the installation, start Docker Desktop once and accept its terms. Then check the
settings:

- **General** — *Use the WSL 2 based engine* is enabled.
- **Resources → WSL Integration** — integration is enabled for the distribution that holds the
  project (for example Ubuntu).

Docker Desktop must be running for any `docker` command to work.

### Verify

In PowerShell:

```powershell
docker version
docker compose version
docker run --rm hello-world
```

### Where to run the project

Two setups work:

- **Inside WSL** (recommended for `uv` and pytest): clone the repository into the Linux file
  system (for example `~/ai-researcher-py`), not under `/mnt/c`, and follow the commands of the
  section below in the WSL shell.
- **In PowerShell**, with the repository on the Windows disk. The test database still runs in
  the container; only the Python test process is native Windows.

If you prefer plain Docker Engine without Docker Desktop, install it inside a WSL 2 Ubuntu
distribution with the commands of *Option B* above and start the daemon with
`sudo service docker start`.

## Run the test database

The container publishes PostgreSQL on host port `5433`. If another PostgreSQL already listens
there, stop it first.

Linux (Mint):

```bash
/usr/lib/postgresql/18/bin/pg_ctl -D /tmp/opencode/pgtest/data stop
```

Windows: stop the local PostgreSQL service, or change the published port in the compose file
and in the URL below.

Then, from the repository root:

```bash
docker compose -f docker/compose.test.yml up -d
docker compose -f docker/compose.test.yml ps        # wait for "healthy"
```

Export the connection string. The value is the disposable test credential of the compose file,
not a secret:

- Linux and WSL:

  ```bash
  export TEST_DATABASE_URL='postgresql+psycopg://research:research@127.0.0.1:5433/research_test'
  ```

- PowerShell:

  ```powershell
  $env:TEST_DATABASE_URL = 'postgresql+psycopg://research:research@127.0.0.1:5433/research_test'
  ```

The suite reads the variable from the process environment only and never loads `.env`, so a
value written into `.env` does not count.

Run the suite and remove the container:

```bash
uv run pytest -q
docker compose -f docker/compose.test.yml down
```

`down` discards the cluster: its data directory lives in `tmpfs`, and nothing is written into
the repository.

Verified on Linux Mint 21.3 on 2026-12-12: `postgres:17-alpine` turned `healthy`, the suite
passed (149 tests) and `down` removed the container and freed port 5433.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `permission denied while trying to connect to the Docker daemon socket` | The user is not in the `docker` group yet: run `newgrp docker` or log out and back in |
| `Cannot connect to the Docker daemon` on Windows | Docker Desktop is not running; start it and wait for the whale icon to settle |
| `docker: command not found` inside WSL | WSL integration is disabled in Docker Desktop → Resources → WSL Integration |
| `docker compose` is unknown | Only the old `docker-compose` binary is installed; install `docker-compose-v2` or `docker-compose-plugin` |
| `Bind for 0.0.0.0:5433 failed: port is already allocated` | Another PostgreSQL listens on `5433`; stop it or change the published port |
| Docker Desktop reports that virtualization is unavailable | Enable virtualization in the BIOS/UEFI and install the *Virtual Machine Platform* Windows feature |
| The test suite still refuses to start | `TEST_DATABASE_URL` is not exported in the current shell; export it again |

## Keeping the machine clean

The test container is disposable; remove it after the run with `docker compose ... down`.
Images and build caches accumulate over time:

```bash
docker system df
docker system prune -f
```

`prune` removes stopped containers, unused networks and dangling images. It never removes a
container that is running.

## Related documents

- [`docs/MVP_0.1.md`](../MVP_0.1.md) §11 — the testing requirements.
- [`README.md`](../../README.md) — how to run the service and the suite.
- [`AGENTS.md`](../../AGENTS.md) §8 — the commands of the project.
