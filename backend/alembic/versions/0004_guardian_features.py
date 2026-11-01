"""Add consented student guardian, goals, focus history, and journal data."""

from alembic import op
import sqlalchemy as sa

revision = "0004_guardian_features"
down_revision = "0003_login_lockout"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "guardian_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("social_limit_minutes", sa.Integer(), nullable=False, server_default="120"),
        sa.Column("warning_threshold_percent", sa.Integer(), nullable=False, server_default="80"),
        sa.Column("limit_reminders_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("break_reminders_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("focus_goal_minutes", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("screen_goal_minutes", sa.Integer(), nullable=False, server_default="120"),
        sa.Column("sleep_goal_hours", sa.Float(), nullable=False, server_default="8"),
        sa.Column("break_goal_minutes", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_guardian_settings_user_id", "guardian_settings", ["user_id"])
    op.create_table(
        "focus_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("planned_minutes", sa.Integer(), nullable=False),
        sa.Column("completed_minutes", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="completed"),
        sa.Column("break_reminders_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_index("ix_focus_sessions_user_id", "focus_sessions", ["user_id"])
    op.create_table(
        "journal_entries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_journal_entries_user_id", "journal_entries", ["user_id"])


def downgrade() -> None:
    op.drop_table("journal_entries")
    op.drop_table("focus_sessions")
    op.drop_table("guardian_settings")
