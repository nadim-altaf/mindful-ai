"""Add user-owned wellbeing goals."""

from alembic import op
import sqlalchemy as sa

revision = "0005_wellbeing_goals"
down_revision = "0004_guardian_features"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "wellbeing_goals",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("goal_type", sa.String(30), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("target_value", sa.Float(), nullable=False),
        sa.Column("unit", sa.String(30), nullable=False),
        sa.Column("period_days", sa.Integer(), nullable=False, server_default="7"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_wellbeing_goals_user_id", "wellbeing_goals", ["user_id"])


def downgrade() -> None:
    op.drop_table("wellbeing_goals")
