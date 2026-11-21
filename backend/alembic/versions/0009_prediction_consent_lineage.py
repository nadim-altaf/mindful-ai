"""Bind derived predictions to the consent grants used to generate them."""

from alembic import op
import sqlalchemy as sa


revision = "0009_prediction_lineage"
down_revision = "0008_granular_consent"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Empty lineage on legacy rows keeps them inaccessible through protected
    # prediction views; existing user data is preserved unchanged.
    op.add_column(
        "risk_predictions",
        sa.Column("consent_event_ids", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
    )


def downgrade() -> None:
    op.drop_column("risk_predictions", "consent_event_ids")
