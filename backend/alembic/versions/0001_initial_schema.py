"""Create consented wellbeing platform tables."""

from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("users", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("email", sa.String(255), nullable=False), sa.Column("password_hash", sa.String(255), nullable=False), sa.Column("full_name", sa.String(160), nullable=False), sa.Column("role", sa.String(20), nullable=False), sa.Column("is_active", sa.Boolean(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()), sa.UniqueConstraint("email"))
    op.create_index("ix_users_email", "users", ["email"])
    op.create_index("ix_users_role", "users", ["role"])
    op.create_table("consents", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False), sa.Column("is_active", sa.Boolean(), nullable=False), sa.Column("given_at", sa.DateTime(timezone=True), server_default=sa.func.now()), sa.Column("withdrawn_at", sa.DateTime(timezone=True)), sa.UniqueConstraint("user_id"))
    op.create_table("survey_responses", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False), sa.Column("phq9_total", sa.Integer(), nullable=False), sa.Column("gad7_total", sa.Integer(), nullable=False), sa.Column("phq9_item_9", sa.Integer(), nullable=False), sa.Column("submitted_at", sa.DateTime(timezone=True), server_default=sa.func.now()))
    op.create_index("ix_survey_responses_user_id", "survey_responses", ["user_id"])
    op.create_table("lifestyle_logs", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False), sa.Column("sleep_hours", sa.Float(), nullable=False), sa.Column("social_activity_per_week", sa.Integer(), nullable=False), sa.Column("attendance_percentage", sa.Float(), nullable=False), sa.Column("gpa_trend", sa.String(20), nullable=False), sa.Column("stress_level", sa.Integer(), nullable=False), sa.Column("year_of_study", sa.Integer(), nullable=False), sa.Column("submitted_at", sa.DateTime(timezone=True), server_default=sa.func.now()))
    op.create_index("ix_lifestyle_logs_user_id", "lifestyle_logs", ["user_id"])
    op.create_table("risk_predictions", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False), sa.Column("stress_risk", sa.String(20), nullable=False), sa.Column("anxiety_risk", sa.String(20), nullable=False), sa.Column("depression_risk", sa.String(20), nullable=False), sa.Column("confidence", sa.JSON(), nullable=False), sa.Column("top_factors", sa.JSON(), nullable=False), sa.Column("reviewed_by_counselor", sa.Boolean(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()))
    op.create_index("ix_risk_predictions_user_id", "risk_predictions", ["user_id"])
    op.create_table("case_notes", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("student_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False), sa.Column("counselor_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False), sa.Column("note", sa.Text(), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()))
    op.create_index("ix_case_notes_student_id", "case_notes", ["student_id"])
    op.create_table("audit_logs", sa.Column("id", sa.Integer(), primary_key=True), sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")), sa.Column("action", sa.String(80), nullable=False), sa.Column("target_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")), sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()))


def downgrade() -> None:
    for table in ("audit_logs", "case_notes", "risk_predictions", "lifestyle_logs", "survey_responses", "consents", "users"):
        op.drop_table(table)
