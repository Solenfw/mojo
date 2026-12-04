"""google sign-in

`google_id` is the Google account id ("sub") an account signs in with, unique and null for accounts that
have never used Google. `hashed_password` becomes nullable: an account created through Google has no
password.

Revision ID: 77fde6759f83
Revises: e3f8a1c27d90
Create Date: 2026-12-05 01:04:40.440843

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "77fde6759f83"
down_revision: Union[str, Sequence[str], None] = "e3f8a1c27d90"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("user", sa.Column("google_id", sa.String(length=255), nullable=True))
    op.create_unique_constraint("user_google_id_key", "user", ["google_id"])
    op.alter_column("user", "hashed_password", existing_type=sa.String(length=255), nullable=True)


def downgrade() -> None:
    # Google-only accounts have no password to restore, so this fails while any exist.
    op.alter_column("user", "hashed_password", existing_type=sa.String(length=255), nullable=False)
    op.drop_constraint("user_google_id_key", "user", type_="unique")
    op.drop_column("user", "google_id")
