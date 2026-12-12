# The service image. Build it from the repository root:
#
#   docker build -f docker/Dockerfile -t ai-researcher:0.1.0 .
#
# The dependencies come from uv.lock and nowhere else; the process runs as `app` (uid 10001)
# and receives DATABASE_URL and API_KEY only at run time.

FROM python:3.13-slim-bookworm AS builder

# The uv version that produced uv.lock. An exact tag keeps the build independent of the day
# it runs on; the image only provides the tool, the dependencies still come from the lockfile.
COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# The dependency layer is cached on the lockfile and the metadata: editing app/ does not
# reinstall anything. --locked makes a stale lockfile a build failure, not a silent resolve.
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev --no-install-project

COPY app ./app
RUN uv sync --locked --no-dev

FROM python:3.13-slim-bookworm AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH"

# A dedicated user with a fixed uid: the image ends with USER app, and nothing in the
# application needs to write to its own code.
RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --create-home --home-dir /home/app app

WORKDIR /app

COPY --from=builder --chown=app:app /app/.venv /app/.venv
COPY --chown=app:app app ./app
COPY --chown=app:app alembic.ini ./
COPY --chown=app:app migrations ./migrations
COPY --chmod=755 --chown=app:app docker/entrypoint.sh /usr/local/bin/entrypoint.sh

USER app

EXPOSE 8000

# The exec form makes uvicorn PID 1: SIGTERM reaches it directly and it drains in-flight
# requests within the same 30 seconds the compose stack allows before SIGKILL.
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--timeout-graceful-shutdown", "30"]
