"""Store consented aggregate Android usage summaries."""

from alembic import op
import sqlalchemy as sa

revision = "0007_device_usage"
down_revision = "0006_study_planner"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "device_usage_summaries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("total_minutes", sa.Integer(), nullable=False),
        sa.Column("social_minutes", sa.Integer(), nullable=False),
        sa.Column("app_breakdown", sa.JSON(), nullable=False),
        sa.Column("source", sa.String(30), nullable=False),
    )
    op.create_index("ix_device_usage_summaries_user_id", "device_usage_summaries", ["user_id"])
    op.create_index("ix_device_usage_summaries_captured_at", "device_usage_summaries", ["captured_at"])


def downgrade() -> None:
    op.drop_index("ix_device_usage_summaries_captured_at", table_name="device_usage_summaries")
    op.drop_index("ix_device_usage_summaries_user_id", table_name="device_usage_summaries")
    op.drop_table("device_usage_summaries")
