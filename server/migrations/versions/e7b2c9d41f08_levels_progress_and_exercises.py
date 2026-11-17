"""seed JLPT levels, start every user at N5, add listening and writing exercises

Revision ID: e7b2c9d41f08
Revises: c3a1f0e2d4b5
Create Date: 2026-11-11 12:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "e7b2c9d41f08"
down_revision: Union[str, Sequence[str], None] = "c3a1f0e2d4b5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Reference data: registration and level gating look levels up by sort_order (1 = N5, the entry level).
LEVELS = [("N5", 1), ("N4", 2), ("N3", 3), ("N2", 4), ("N1", 5)]


def upgrade() -> None:
    # A database seeded earlier may already hold some of these (seed_demo used to create N5-N3).
    for name, sort_order in LEVELS:
        op.execute(
            sa.text(
                "INSERT INTO proficiency_level (name, sort_order) VALUES (:name, :sort_order) ON CONFLICT DO NOTHING"
            ).bindparams(name=name, sort_order=sort_order)
        )
    op.execute(
        'UPDATE "user" SET current_level_id = (SELECT id FROM proficiency_level ORDER BY sort_order LIMIT 1) '
        "WHERE current_level_id IS NULL"
    )

    op.create_table(
        "listening_exercise",
        sa.Column("id", sa.Integer(), sa.Identity(always=False, start=1), nullable=False),
        sa.Column("lesson_id", sa.Integer(), nullable=False),
        sa.Column("mode", sa.String(length=20), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("media_url", sa.String(length=500), nullable=False),
        sa.Column("poster_url", sa.String(length=500), nullable=True),
        sa.Column("content", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("xp_reward", sa.Integer(), server_default=sa.text("10"), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["lesson_id"],
            ["lesson.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_listening_exercise_lesson_id"), "listening_exercise", ["lesson_id"], unique=False)
    op.create_table(
        "listening_exercise_attempt",
        sa.Column("id", sa.Integer(), sa.Identity(always=False, start=1), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("exercise_id", sa.Integer(), nullable=False),
        sa.Column("score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("passed", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("xp_earned", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["exercise_id"],
            ["listening_exercise.id"],
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["user.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_listening_exercise_attempt_user_id"), "listening_exercise_attempt", ["user_id"], unique=False
    )
    op.create_table(
        "writing_exercise",
        sa.Column("id", sa.Integer(), sa.Identity(always=False, start=1), nullable=False),
        sa.Column("lesson_id", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(length=30), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("content", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("xp_reward", sa.Integer(), server_default=sa.text("10"), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["lesson_id"],
            ["lesson.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_writing_exercise_lesson_id"), "writing_exercise", ["lesson_id"], unique=False)
    op.create_table(
        "writing_exercise_attempt",
        sa.Column("id", sa.Integer(), sa.Identity(always=False, start=1), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("exercise_id", sa.Integer(), nullable=False),
        sa.Column("score", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("passed", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("xp_earned", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["exercise_id"],
            ["writing_exercise.id"],
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["user.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_writing_exercise_attempt_user_id"), "writing_exercise_attempt", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_writing_exercise_attempt_user_id"), table_name="writing_exercise_attempt")
    op.drop_table("writing_exercise_attempt")
    op.drop_index(op.f("ix_writing_exercise_lesson_id"), table_name="writing_exercise")
    op.drop_table("writing_exercise")
    op.drop_index(op.f("ix_listening_exercise_attempt_user_id"), table_name="listening_exercise_attempt")
    op.drop_table("listening_exercise_attempt")
    op.drop_index(op.f("ix_listening_exercise_lesson_id"), table_name="listening_exercise")
    op.drop_table("listening_exercise")
    # Levels and users' current levels are left as they are: other rows may point at the levels by now.
