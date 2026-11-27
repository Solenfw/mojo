"""user role and disabled accounts

`role` is learner or admin; admins can open the /admin routes. A set `disabled_at` stops the account
from signing in (its sessions are revoked when it's disabled).

Revision ID: d7e2b9a4c615
Revises: c6f1a3e8b902
Create Date: 2026-11-26 10:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "d7e2b9a4c615"
down_revision: Union[str, Sequence[str], None] = "c6f1a3e8b902"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("user", sa.Column("role", sa.String(length=20), server_default=sa.text("'learner'"), nullable=False))
    op.add_column("user", sa.Column("disabled_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("user", "disabled_at")
    op.drop_column("user", "role")
