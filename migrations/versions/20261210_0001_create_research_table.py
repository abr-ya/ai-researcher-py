"""Create the research table.

Revision ID: 20261210_0001
Revises:
Create Date: 2026-12-10

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261210_0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the table a research task is stored in."""
    op.create_table(
        "research",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("task", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_research"),
        sa.CheckConstraint(
            "length(btrim(title)) > 0", name=op.f("ck_research_title_not_blank")
        ),
        sa.CheckConstraint(
            "length(btrim(task)) > 0", name=op.f("ck_research_task_not_blank")
        ),
    )


def downgrade() -> None:
    """Drop the table and every research task stored in it."""
    op.drop_table("research")
