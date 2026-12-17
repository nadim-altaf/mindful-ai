"""Bind registered and stored model outputs to provenance manifests."""

from alembic import op
import sqlalchemy as sa


revision = "0012_model_provenance_lineage"
down_revision = "0011_counselor_student_assignments"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "model_registry",
        sa.Column("provenance_sha256", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "risk_predictions",
        sa.Column("model_version", sa.String(length=50), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("risk_predictions", "model_version")
    op.drop_column("model_registry", "provenance_sha256")
