"""Add append-only, purpose-specific consent history.

Legacy `consents` rows are intentionally left untouched and are not copied into
purpose grants. An old all-purpose grant is not evidence of acceptance of each
new data purpose; users must explicitly choose the new categories.
"""

from alembic import op
import sqlalchemy as sa


revision = "0008_granular_consent"
down_revision = "0007_device_usage"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "consent_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("purpose", sa.String(length=40), nullable=False),
        sa.Column("is_granted", sa.Boolean(), nullable=False),
        sa.Column("version", sa.String(length=30), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_consent_events_user_id", "consent_events", ["user_id"])
    op.create_index("ix_consent_events_purpose", "consent_events", ["purpose"])
    op.create_index("ix_consent_events_user_purpose_id", "consent_events", ["user_id", "purpose", "id"])


def downgrade() -> None:
    op.drop_index("ix_consent_events_user_purpose_id", table_name="consent_events")
    op.drop_index("ix_consent_events_purpose", table_name="consent_events")
    op.drop_index("ix_consent_events_user_id", table_name="consent_events")
    op.drop_table("consent_events")
