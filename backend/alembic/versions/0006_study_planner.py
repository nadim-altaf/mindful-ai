"""Add consented study planner tasks and distraction logs."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0006_study_planner"
down_revision = "0005_wellbeing_goals"
branch_labels = None
depends_on = None


def upgrade() -> None:
    connection = op.get_bind()
    tables = set(inspect(connection).get_table_names())
    if "study_tasks" not in tables:
        op.create_table(
            "study_tasks",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("title", sa.String(160), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("estimated_minutes", sa.Integer(), nullable=False),
            sa.Column("priority", sa.String(10), nullable=False, server_default="medium"),
            sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_study_tasks_user_id", "study_tasks", ["user_id"])
        op.create_index("ix_study_tasks_due_at", "study_tasks", ["due_at"])
        op.create_index("ix_study_tasks_status", "study_tasks", ["status"])
    with op.batch_alter_table("focus_sessions") as batch:
        batch.add_column(sa.Column("task_id", sa.Integer(), nullable=True))
        batch.create_foreign_key("fk_focus_sessions_task_id", "study_tasks", ["task_id"], ["id"], ondelete="SET NULL")
    op.create_index("ix_focus_sessions_task_id", "focus_sessions", ["task_id"])
    op.create_table(
        "planner_preferences",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("available_start", sa.String(5), nullable=False, server_default="09:00"),
        sa.Column("available_end", sa.String(5), nullable=False, server_default="17:00"),
        sa.Column("break_minutes", sa.Integer(), nullable=False, server_default="10"),
        sa.Column("commitments", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_planner_preferences_user_id", "planner_preferences", ["user_id"])
    op.create_table(
        "distraction_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category", sa.String(30), nullable=False),
        sa.Column("note", sa.String(500), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("focus_session_id", sa.Integer(), sa.ForeignKey("focus_sessions.id", ondelete="SET NULL"), nullable=True),
    )
    op.create_index("ix_distraction_logs_user_id", "distraction_logs", ["user_id"])


def downgrade() -> None:
    op.drop_table("distraction_logs")
    op.drop_table("planner_preferences")
    with op.batch_alter_table("focus_sessions") as batch:
        batch.drop_constraint("fk_focus_sessions_task_id", type_="foreignkey")
        batch.drop_column("task_id")
    op.drop_table("study_tasks")
