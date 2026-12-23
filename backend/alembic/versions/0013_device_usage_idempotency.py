"""Add user-scoped idempotency keys to device usage records."""

from alembic import op
import sqlalchemy as sa


revision = "0013_device_usage_idempotency"
down_revision = "0012_model_provenance_lineage"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "device_usage_summaries",
        sa.Column("idempotency_key", sa.String(length=36), nullable=True),
    )
    op.create_index(
        "uq_device_usage_user_idempotency_key",
        "device_usage_summaries",
        ["user_id", "idempotency_key"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_device_usage_user_idempotency_key", table_name="device_usage_summaries")
    op.drop_column("device_usage_summaries", "idempotency_key")
