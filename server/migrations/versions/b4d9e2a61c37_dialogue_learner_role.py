"""dialogue learner role

A dialogue can name the speaker the learner plays (DATA_FORMAT.md, `learner`). Null keeps the old rule:
the app plays the opening speaker and the learner plays everyone else.

Revision ID: b4d9e2a61c37
Revises: a8c3e5f17d20
Create Date: 2026-11-22 10:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "b4d9e2a61c37"
down_revision: Union[str, Sequence[str], None] = "a8c3e5f17d20"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("dialogue", sa.Column("learner_role", sa.String(length=50), nullable=True))


def downgrade() -> None:
    op.drop_column("dialogue", "learner_role")
