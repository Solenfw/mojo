"""content keys for the importer; translations are English only

Every table the content importer writes gets a stable `content_key` (see server/docs/DATA_FORMAT.md),
so re-importing updates rows in place instead of duplicating them. The Vietnamese translation columns
become neutral English ones; the Vietnamese text in them is dropped (it is not kept anywhere).

Revision ID: a8c3e5f17d20
Revises: f4a8d2c61b3e
Create Date: 2026-11-19 12:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "a8c3e5f17d20"
down_revision: Union[str, Sequence[str], None] = "f4a8d2c61b3e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


CONTENT_TABLES = (
    "course",
    "lesson",
    "vocabulary",
    "reading_passage",
    "dialogue",
    "kanji_practice",
    "listening_exercise",
    "writing_exercise",
)


def upgrade() -> None:
    for table in CONTENT_TABLES:
        op.add_column(table, sa.Column("content_key", sa.String(length=200), nullable=True))
        op.create_unique_constraint(f"{table}_content_key_key", table, ["content_key"])

    op.alter_column("reading_passage", "content_vietnamese", new_column_name="translation")
    op.alter_column("listening_practice", "transcript_vietnamese", new_column_name="transcript_translation")
    op.execute("UPDATE reading_passage SET translation = NULL")
    op.execute("UPDATE listening_practice SET transcript_translation = NULL")


def downgrade() -> None:
    # The Vietnamese text was dropped on upgrade; the columns come back with whatever English is in them.
    op.alter_column("listening_practice", "transcript_translation", new_column_name="transcript_vietnamese")
    op.alter_column("reading_passage", "translation", new_column_name="content_vietnamese")

    for table in reversed(CONTENT_TABLES):
        op.drop_constraint(f"{table}_content_key_key", table, type_="unique")
        op.drop_column(table, "content_key")
