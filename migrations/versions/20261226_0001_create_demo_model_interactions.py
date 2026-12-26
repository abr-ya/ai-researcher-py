"""Create durable technical demo model interactions.

Revision ID: 20261226_0001
Revises: 20261222_0001
Create Date: 2026-12-26

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261226_0001"
down_revision: str | None = "20261222_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the independent demo interaction table."""
    op.create_table(
        "demo_model_interactions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tester_id", sa.Uuid(), nullable=False),
        sa.Column("question_id", sa.String(length=64), nullable=False),
        sa.Column("outcome", sa.String(length=16), nullable=False),
        sa.Column("answer", sa.Text(), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_demo_model_interactions"),
        sa.ForeignKeyConstraint(
            ["tester_id"],
            ["demo_testers.id"],
            name="fk_demo_model_interactions_tester_id_demo_testers",
        ),
        sa.CheckConstraint(
            "outcome IN ('reserved', 'succeeded', 'failed')",
            name="ck_demo_model_interactions_valid_outcome",
        ),
        sa.CheckConstraint(
            "(outcome = 'succeeded' AND answer IS NOT NULL AND "
            "length(answer) BETWEEN 1 AND 1000) OR "
            "(outcome <> 'succeeded' AND answer IS NULL)",
            name="ck_demo_model_interactions_answer_matches_outcome",
        ),
        sa.CheckConstraint(
            "(input_tokens IS NULL OR input_tokens >= 0) AND "
            "(output_tokens IS NULL OR output_tokens >= 0)",
            name="ck_demo_model_interactions_usage_nonnegative",
        ),
        sa.CheckConstraint(
            "duration_ms IS NULL OR duration_ms BETWEEN 0 AND 60000",
            name="ck_demo_model_interactions_duration_bounded",
        ),
    )
    op.create_index(
        "ix_demo_model_interactions_tester_id",
        "demo_model_interactions",
        ["tester_id"],
    )


def downgrade() -> None:
    """Remove only the demo interaction table."""
    op.drop_index(
        "ix_demo_model_interactions_tester_id",
        table_name="demo_model_interactions",
    )
    op.drop_table("demo_model_interactions")
