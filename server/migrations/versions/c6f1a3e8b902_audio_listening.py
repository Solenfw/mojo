"""listening is audio with questions and a fill-in task

Listening exercises change shape: one audio file, multiple-choice questions and a fill-in task (see
server/docs/DATA_FORMAT.md), with an optional script the learner can download after the attempt. The
video and dictation modes are gone, so existing exercises and their attempts are deleted (they can't be
read in the new shape; re-import the content). The older multiple-choice listening tables, which no page
used, are dropped. XP already earned stays on users and in the activity log.

Revision ID: c6f1a3e8b902
Revises: b4d9e2a61c37
Create Date: 2026-11-23 10:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "c6f1a3e8b902"
down_revision: Union[str, Sequence[str], None] = "b4d9e2a61c37"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("DELETE FROM listening_exercise_attempt")
    op.execute("DELETE FROM listening_exercise")
    op.drop_column("listening_exercise", "mode")
    op.drop_column("listening_exercise", "poster_url")
    op.alter_column("listening_exercise", "media_url", new_column_name="audio_url")
    op.add_column("listening_exercise", sa.Column("script_url", sa.String(length=500), nullable=True))

    op.drop_table("listening_attempt")
    op.drop_table("listening_question_option")
    op.drop_table("listening_question")
    op.drop_table("listening_practice")


def downgrade() -> None:
    # The tables and columns come back empty; the deleted exercises and attempts are not restored.
    op.create_table(
        "listening_practice",
        sa.Column("id", sa.Integer(), sa.Identity(always=False, start=1), nullable=False),
        sa.Column("lesson_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("source_type", sa.String(length=50), nullable=False),
        sa.Column("audio_url", sa.String(length=500), nullable=True),
        sa.Column("transcript_japanese", sa.Text(), nullable=True),
        sa.Column("transcript_translation", sa.Text(), nullable=True),
        sa.Column("xp_reward", sa.Integer(), server_default=sa.text("10"), nullable=False),
        sa.ForeignKeyConstraint(["lesson_id"], ["lesson.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "listening_question",
        sa.Column("id", sa.Integer(), sa.Identity(always=False, start=1), nullable=False),
        sa.Column("practice_id", sa.Integer(), nullable=False),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["practice_id"], ["listening_practice.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "listening_question_option",
        sa.Column("id", sa.Integer(), sa.Identity(always=False, start=1), nullable=False),
        sa.Column("question_id", sa.Integer(), nullable=False),
        sa.Column("option_text", sa.Text(), nullable=False),
        sa.Column("is_correct", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.ForeignKeyConstraint(["question_id"], ["listening_question.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "listening_attempt",
        sa.Column("id", sa.Integer(), sa.Identity(always=False, start=1), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("practice_id", sa.Integer(), nullable=False),
        sa.Column("score", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("passed", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("xp_earned", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["practice_id"], ["listening_practice.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    op.execute("DELETE FROM listening_exercise_attempt")
    op.execute("DELETE FROM listening_exercise")
    op.drop_column("listening_exercise", "script_url")
    op.alter_column("listening_exercise", "audio_url", new_column_name="media_url")
    op.add_column("listening_exercise", sa.Column("poster_url", sa.String(length=500), nullable=True))
    op.add_column("listening_exercise", sa.Column("mode", sa.String(length=20), nullable=False))
