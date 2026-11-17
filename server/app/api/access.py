"""Level gating for routes: content above the learner's level is refused with 403 (app.services.progress)."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import level_locked
from app.models import User
from app.services import progress
from app.services.progress import LevelLockedError


async def require_lesson_open(db: AsyncSession, user: User, lesson_id: int) -> None:
    try:
        await progress.ensure_lesson_open(db, user, lesson_id)
    except LevelLockedError:
        raise level_locked() from None


async def require_level_open(db: AsyncSession, user: User, level_id: int) -> None:
    try:
        await progress.ensure_level_open(db, user, level_id)
    except LevelLockedError:
        raise level_locked() from None
