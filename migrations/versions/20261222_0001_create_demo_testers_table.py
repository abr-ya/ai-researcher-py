"""Create the demo_testers table.

Revision ID: 20261222_0001
Revises: 20261210_0001
Create Date: 2026-12-22

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261222_0001"
down_revision: str | None = "20261210_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the table of temporary demo testers."""
    op.create_table(
        "demo_testers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("secret_hash", sa.String(length=255), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_demo_testers"),
        sa.UniqueConstraint("username", name="uq_demo_testers_username"),
        sa.CheckConstraint(
            "length(btrim(username)) > 0",
            name=op.f("ck_demo_testers_username_not_blank"),
        ),
        sa.CheckConstraint(
            "length(btrim(secret_hash)) > 0",
            name=op.f("ck_demo_testers_secret_hash_not_blank"),
        ),
    )


def downgrade() -> None:
    """Drop the table and every tester stored in it."""
    op.drop_table("demo_testers")
