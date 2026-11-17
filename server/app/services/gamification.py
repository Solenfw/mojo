"""XP, streaks and hearts."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ActivityLog, Skill, User

MAX_HEARTS = 5
HEART_REGENERATION_RATE = timedelta(hours=4)  # 1 heart per 4 hours
HEART_REFILL_COST = 10  # gems


class NotEnoughGemsError(Exception):
    pass


class HeartsAlreadyFullError(Exception):
    pass


async def award_xp(db: AsyncSession, user: User, *, skill_code: str, xp: int, now: datetime, tz: ZoneInfo) -> None:
    """
    Record a finished practice: it is logged and counts towards today's streak and daily goal whether or not
    it earned XP, and any XP is added. `tz` is the learner's timezone, which decides what "today" is.
    The caller commits.
    """
    record_practice_day(user, now.astimezone(tz).date())
    skill_id = await db.scalar(select(Skill.id).where(Skill.code == skill_code))
    db.add(ActivityLog(user_id=user.id, skill_id=skill_id, xp_earned=max(xp, 0), created_at=now))
    if xp > 0:
        user.xp = User.xp + xp  # evaluated in SQL, so concurrent awards don't overwrite each other


def record_practice_day(user: User, today: date) -> None:
    """Practising on consecutive days adds to the streak; after a missed day it starts again at 1."""
    last = user.last_activity_date
    if last is not None and last >= today:  # already counted (or a later day, after a timezone change)
        return
    user.streak = user.streak + 1 if last == today - timedelta(days=1) else 1
    user.last_activity_date = today


def current_streak(user: User, today: date) -> int:
    """The streak as of `today`: it holds while the last practice was today or yesterday, and is 0 after a miss."""
    last = user.last_activity_date
    return user.streak if last is not None and last >= today - timedelta(days=1) else 0


def regenerate_hearts(user: User, now: datetime) -> None:
    """Credit hearts earned since the last update, keeping any partial period."""
    if user.hearts >= MAX_HEARTS or user.hearts_last_updated is None:
        user.hearts_last_updated = now  # the timer starts when a heart is missing
        return
    earned = (now - user.hearts_last_updated) // HEART_REGENERATION_RATE
    if earned:
        user.hearts = min(MAX_HEARTS, user.hearts + earned)
        user.hearts_last_updated += earned * HEART_REGENERATION_RATE


def refill_hearts(user: User, now: datetime) -> None:
    regenerate_hearts(user, now)
    if user.hearts >= MAX_HEARTS:
        raise HeartsAlreadyFullError
    if user.gems < HEART_REFILL_COST:
        raise NotEnoughGemsError
    user.gems -= HEART_REFILL_COST
    user.hearts = MAX_HEARTS
    user.hearts_last_updated = now
