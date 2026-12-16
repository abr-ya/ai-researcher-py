#!/bin/sh
# Replace this shell with the server so that the server itself receives SIGTERM and
# shuts down gracefully. Migrations are a release step, not startup behavior: a release
# runs `alembic upgrade head` once through a one-off container (ops/deploy.sh) before the
# service switches to the new image, and an ordinary start or restart never runs Alembic.
set -eu

: "${DATABASE_URL:?DATABASE_URL is not set: the container has no database to reach}"

exec "$@"
