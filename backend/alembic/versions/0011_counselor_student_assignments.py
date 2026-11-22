"""Add explicit counselor-to-student access grants."""

from alembic import op
import sqlalchemy as sa


revision = "0011_counselor_student_assignments"
down_revision = "0010_refresh_session_families"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "counselor_student_assignments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("counselor_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("student_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("assigned_by", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("assigned_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("counselor_id", "student_id", name="uq_counselor_student_assignment"),
    )
    op.create_index(
        "ix_counselor_student_assignments_counselor_id",
        "counselor_student_assignments",
        ["counselor_id"],
    )
    op.create_index(
        "ix_counselor_student_assignments_student_id",
        "counselor_student_assignments",
        ["student_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_counselor_student_assignments_student_id", table_name="counselor_student_assignments")
    op.drop_index("ix_counselor_student_assignments_counselor_id", table_name="counselor_student_assignments")
    op.drop_table("counselor_student_assignments")
