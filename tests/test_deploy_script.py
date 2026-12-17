"""The guarded release path, asserted from the files that define it.

A real deployment needs the VPS and the registry, so the rules that would otherwise
regress silently are checked against `ops/deploy.sh` and `ops/smoke-test.sh` themselves:
the digest-only image gate, the exclusive lock, the disk preflight, the one-off
migration, the bounded verification, the conditional rollback and the retention limits.
The live path is exercised by `ops/tests/deploy-check.sh` and recorded in the change.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = (ROOT / "ops" / "deploy.sh").read_text(encoding="utf-8")
SMOKE = (ROOT / "ops" / "smoke-test.sh").read_text(encoding="utf-8")


def test_the_release_accepts_only_the_project_ghcr_digest():
    assert (
        'REPO="${DEPLOY_IMAGE_REPOSITORY:-ghcr.io/abr-ya/ai-researcher-py}"' in DEPLOY
    )
    assert '[[ "$TARGET" == "$REPO"@sha256:* ]]' in DEPLOY
    assert '[[ "${TARGET#"$REPO"@sha256:}" =~ ^[0-9a-f]{64}$ ]]' in DEPLOY
    assert "no tags, no other repository" in DEPLOY


def test_the_release_is_serialized_with_a_non_blocking_host_lock():
    assert "exec 9>" in DEPLOY
    assert "flock -n 9" in DEPLOY
    assert "another release holds" in DEPLOY


def test_the_release_checks_disk_before_touching_anything():
    assert "DEPLOY_MIN_FREE_MB" in DEPLOY
    assert "free_mb" in DEPLOY
    assert DEPLOY.index("free_mb") < DEPLOY.index("docker pull")


def test_the_release_state_is_atomic_and_restricted():
    assert "os.replace(tmp, path)" in DEPLOY
    assert "0o600" in DEPLOY
    assert "chmod 700" in DEPLOY


def test_the_release_never_builds():
    assert "up -d --no-build" in DEPLOY
    assert "docker build" not in DEPLOY


def test_migrations_run_once_as_a_release_step():
    assert "alembic upgrade head" in DEPLOY
    assert "run --rm --no-deps" in DEPLOY
    assert "alembic downgrade" not in DEPLOY


def test_the_verification_is_bounded():
    assert "DEPLOY_HEALTH_WAIT" in DEPLOY
    assert "timeout \"$SMOKE_TIMEOUT\"" in DEPLOY
    assert "DEPLOY_SMOKE_TIMEOUT" in DEPLOY


def test_the_release_waits_for_container_health_before_the_smoke():
    # The Docker health state lags readiness by up to a check interval; the smoke's own
    # container-health gate would otherwise fail a freshly switched healthy service.
    marker = "# " + "-" * 64 + " verification"
    verification = DEPLOY[DEPLOY.index(marker) :]
    assert (
        verification.index("wait_ready")
        < verification.index("wait_container_healthy")
        < verification.index("smoke_release")
    )
    rollback_block = DEPLOY[
        DEPLOY.index("fail_after_up") : DEPLOY.index("arguments and validation")
    ]
    assert (
        rollback_block.index("wait_ready")
        < rollback_block.index("wait_container_healthy")
        < rollback_block.index("smoke_release")
    )


def test_a_rollback_cannot_hide_a_failed_release():
    assert "log_release" in DEPLOY
    assert "result=failed" in DEPLOY
    # The failure record is written even on the restored path, before any exit.
    assert 'echo "deploy: RELEASE FAILED but the previous release' in DEPLOY


def test_the_finalize_records_the_new_image_id_as_quoted_json():
    # The image ID is collected into a variable first: a command substitution embedded
    # directly in the JSON word once lost its protective quotes and produced invalid JSON.
    assert 'NEW_ID="$(docker image inspect' in DEPLOY
    assert '\\"image_id\\": \\"$NEW_ID\\"' in DEPLOY


def test_the_deploy_log_records_real_key_value_fields():
    # Callers pass ready key=value words; the log writer must split each word on the
    # first '=' instead of zipping alternating arguments.
    assert "partition(\"=\")" in DEPLOY


def test_the_host_release_result_is_emitted_for_the_deploy_job():
    assert 'print("HOST_RELEASE_RESULT=" + line)' in DEPLOY
    assert '"smoke_finished_utc=$SMOKE_FINISHED_UTC"' in DEPLOY


def test_retention_never_prunes_globally_on_the_shared_host():
    assert "image prune" not in DEPLOY
    assert "system prune" not in DEPLOY
    assert "builder prune" not in DEPLOY
    assert "$REPO" in DEPLOY.split("retention: only this project")[1]


def test_the_release_smoke_mode_keeps_the_gate_and_drops_maintenance():
    assert "--release) RELEASE=1" in SMOKE
    assert '[ "$RELEASE" = 0 ] && [ -d "$REPO/.git"' in SMOKE
    assert "certbot timer is scheduled" in SMOKE.split('if [ "$RELEASE" = 0 ]; then')[1]
    # The release gate still verifies the external HTTPS API, TLS and the container.
    release_block = SMOKE[: SMOKE.index('if [ "$RELEASE" = 0 ] && [ -d "$REPO/.git" ]; then')]
    for gate in ('"$BASE/health/ready"', "plain HTTP redirects", "certificate", '"$CONTAINER"'):
        assert gate in release_block
