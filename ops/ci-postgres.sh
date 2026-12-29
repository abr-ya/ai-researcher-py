#!/usr/bin/env bash
# Start the disposable CI database after workflow steps begin, so image pull fallback is possible.
set -euo pipefail

primary_image=public.ecr.aws/docker/library/postgres:17-alpine
fallback_image=postgres:17-alpine
container_name=ci-postgres

if docker pull "$primary_image"; then
  image=$primary_image
else
  echo 'ECR Public pull failed; trying the official Docker Hub PostgreSQL image.' >&2
  image=
  for attempt in 1 2 3; do
    if docker pull "$fallback_image"; then
      image=$fallback_image
      break
    fi
    if (( attempt < 3 )); then
      sleep "$((attempt * 5))"
    fi
  done
fi

if [[ -z "$image" ]]; then
  echo 'Could not pull the CI PostgreSQL image from either public registry.' >&2
  exit 1
fi

docker run --detach --rm --name "$container_name" \
  --env POSTGRES_USER=research \
  --env POSTGRES_PASSWORD=research \
  --env POSTGRES_DB=research_test \
  --publish 127.0.0.1:5433:5432 \
  --health-cmd 'pg_isready -U research -d research_test' \
  --health-interval 2s --health-timeout 3s --health-retries 30 \
  "$image" >/dev/null

fail_health() {
  echo "CI PostgreSQL did not become healthy: $1" >&2
  docker rm -f "$container_name" >/dev/null 2>&1 || true
  exit 1
}

for _ in {1..30}; do
  status=$(docker inspect --format '{{.State.Health.Status}}' "$container_name") \
    || fail_health 'container exited or inspection failed'
  case "$status" in
    healthy)
      echo "CI PostgreSQL is healthy (image: $image)."
      exit 0
      ;;
    unhealthy)
      fail_health 'Docker health check failed'
      ;;
  esac
  sleep 2
done

fail_health 'readiness deadline exceeded'
