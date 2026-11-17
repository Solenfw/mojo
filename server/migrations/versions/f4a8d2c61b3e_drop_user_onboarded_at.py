"""drop user.onboarded_at (removed from the model; is_onboarded is the only onboarding flag)

Revision ID: f4a8d2c61b3e
Revises: e7b2c9d41f08
Create Date: 2026-11-17 12:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "f4a8d2c61b3e"
down_revision: Union[str, Sequence[str], None] = "e7b2c9d41f08"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_column("user", "onboarded_at")


def downgrade() -> None:
    # The timestamps are gone; the column comes back empty.
    op.add_column("user", sa.Column("onboarded_at", sa.DateTime(timezone=True), nullable=True))
