"""
Daily practice goals. The learner picks a daily study time at onboarding (or on their profile); the server
doesn't measure time, so the goal and the progress towards it are counted in practices.
"""

from collections import defaultdict
from datetime import date
from zoneinfo import ZoneInfo

from sqlalchemy import Date, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ActivityLog, Skill, User

MINUTES_PER_PRACTICE = 5  # roughly one passage, exercise, kanji or dialogue
VOCAB_REVIEWS_PER_PRACTICE = 10  # flashcards are quick, so ten reviews make one practice


def daily_goal(minutes: int | None) -> int | None:
    """Practices per day for a daily study time (10 min -> 2, 60 min -> 12); None if no time is set."""
    return max(1, minutes // MINUTES_PER_PRACTICE) if minutes else None


async def practices_by_day(db: AsyncSession, user: User, *, first_day: date, tz: ZoneInfo) -> dict[date, int]:
    """
    Finished practices per local day from `first_day` on, from the activity log (one row per practice,
    with or without XP). Vocabulary counts one practice per VOCAB_REVIEWS_PER_PRACTICE cards that day.
    """
    day = cast(func.timezone(tz.key, ActivityLog.created_at), Date).label("day")
    is_vocab = (Skill.code == "vocab").label("is_vocab")
    rows = await db.execute(
        select(day, is_vocab, func.count().label("practices"))
        .join(Skill, Skill.id == ActivityLog.skill_id)
        .where(ActivityLog.user_id == user.id, day >= first_day)
        .group_by(day, is_vocab)
    )
    counts: dict[date, int] = defaultdict(int)
    for row in rows:
        counts[row.day] += row.practices // VOCAB_REVIEWS_PER_PRACTICE if row.is_vocab else row.practices
    return dict(counts)
