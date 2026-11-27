"""
Managing accounts from the admin portal. Admins can't change their own role or disable themselves, so
there is always an admin left who can undo a mistake.
"""

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User
from app.services import auth, progress


class SelfChangeError(Exception):
    """An admin tried to change their own role or disable their own account."""


async def update_user(
    db: AsyncSession,
    actor: User,
    user: User,
    *,
    role: str | None = None,
    level_id: int | None = None,
    disabled: bool | None = None,
) -> None:
    """
    Apply the changes that were given. Moving a learner's level opens (or closes) levels exactly as their
    own progress would; disabling signs them out everywhere at once. The caller commits.
    """
    if user.id == actor.id and ((role is not None and role != user.role) or disabled):
        raise SelfChangeError
    if level_id is not None:
        await progress.set_level(db, user, level_id)  # raises UnknownLevelError
    if role is not None:
        user.role = role
    if disabled and user.disabled_at is None:
        user.disabled_at = datetime.now(UTC)
        await auth.revoke_all_sessions(db, user)
    elif disabled is False:
        user.disabled_at = None
    user.updated_at = datetime.now(UTC)
