"""user avatar

`avatar_path` is the key of the learner's uploaded picture in the media bucket (served under
MEDIA_BASE_URL). Null means no picture: the client shows the default one.

Revision ID: e3f8a1c27d90
Revises: d7e2b9a4c615
Create Date: 2026-12-04 10:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "e3f8a1c27d90"
down_revision: Union[str, Sequence[str], None] = "d7e2b9a4c615"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("user", sa.Column("avatar_path", sa.String(length=255), nullable=True))


def downgrade() -> None:
    op.drop_column("user", "avatar_path")
