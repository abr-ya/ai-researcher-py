#!/bin/sh
# Bring the database to the head of the migration chain, then replace this shell with the
# server so that the server itself receives SIGTERM and shuts down gracefully.
set -eu

: "${DATABASE_URL:?DATABASE_URL is not set: the container has no database to migrate}"

alembic upgrade head

exec "$@"
