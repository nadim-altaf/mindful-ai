"""Group rotating refresh tokens into revocable client sessions."""

from alembic import op
import sqlalchemy as sa


revision = "0010_refresh_session_families"
down_revision = "0009_prediction_lineage"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Nullable to preserve legacy rows without inventing session relationships.
    # A legacy token receives a family id when it is next rotated.
    op.add_column("refresh_tokens", sa.Column("family_id", sa.String(length=64), nullable=True))
    op.create_index("ix_refresh_tokens_family_id", "refresh_tokens", ["family_id"])


def downgrade() -> None:
    op.drop_index("ix_refresh_tokens_family_id", table_name="refresh_tokens")
    op.drop_column("refresh_tokens", "family_id")
