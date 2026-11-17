"""The signed-in user: account, dashboard summary, learning profile and level progress."""

from datetime import date, datetime, timedelta

from fastapi import APIRouter
from sqlalchemy import Date, cast, func, select

from app.api.deps import CurrentUser, DbSession, LocalTimezone
from app.models import ActivityLog, LearnerProfile, ProficiencyLevel, Skill, User
from app.schemas import (
    DailyActivity,
    DashboardData,
    DashboardResponse,
    DashboardUser,
    LevelProgressRead,
    ProfileData,
    ProfileResponse,
    ProgressData,
    ProgressResponse,
    SkillCompletionRead,
    SkillProgress,
    UserRead,
)
from app.services import progress
from app.services.gamification import current_streak

router = APIRouter(prefix="/users", tags=["users"])

ACTIVITY_DAYS = 7


def _avatar_url(user: User) -> str:
    return f"https://api.dicebear.com/7.x/avataaars/svg?seed={user.username}"


async def _level_name(db: DbSession, user: User) -> str | None:
    if user.current_level_id is None:
        return None
    return await db.scalar(select(ProficiencyLevel.name).where(ProficiencyLevel.id == user.current_level_id))


@router.get("/me", response_model=UserRead)
async def read_users_me(current_user: CurrentUser, tz: LocalTimezone) -> UserRead:
    user = UserRead.model_validate(current_user)
    user.streak = current_streak(current_user, datetime.now(tz).date())
    return user


@router.get("/me/dashboard", response_model=DashboardResponse)
async def get_dashboard(db: DbSession, current_user: CurrentUser, tz: LocalTimezone) -> DashboardResponse:
    """XP per day (the learner's local days) over the last week and XP per skill, both from the activity log."""
    today = datetime.now(tz).date()
    first_day = today - timedelta(days=ACTIVITY_DAYS - 1)
    day = cast(func.timezone(tz.key, ActivityLog.created_at), Date)
    xp_by_day: dict[date, int] = {
        row.day: row.xp
        for row in await db.execute(
            select(day.label("day"), func.sum(ActivityLog.xp_earned).label("xp"))
            .where(ActivityLog.user_id == current_user.id, day >= first_day)
            .group_by(day)
        )
    }
    skills = await db.execute(
        select(Skill.code, func.coalesce(func.sum(ActivityLog.xp_earned), 0).label("xp"))
        .outerjoin(ActivityLog, (ActivityLog.skill_id == Skill.id) & (ActivityLog.user_id == current_user.id))
        .group_by(Skill.id, Skill.code)
        .order_by(Skill.id)
    )

    return DashboardResponse(
        data=DashboardData(
            user=DashboardUser(
                name=current_user.full_name or current_user.username,
                xp=current_user.xp,
                streak=current_streak(current_user, today),
                level=await _level_name(db, current_user),
                avatar_url=_avatar_url(current_user),
            ),
            activity=[
                DailyActivity(
                    day=first_day + timedelta(days=offset), xp=xp_by_day.get(first_day + timedelta(days=offset), 0)
                )
                for offset in range(ACTIVITY_DAYS)
            ],
            skills=[SkillProgress(skill=row.code, xp=row.xp) for row in skills],
        )
    )


@router.get("/me/profile", response_model=ProfileResponse)
async def get_profile(db: DbSession, current_user: CurrentUser, tz: LocalTimezone) -> ProfileResponse:
    profile = await db.scalar(select(LearnerProfile).where(LearnerProfile.user_id == current_user.id))
    return ProfileResponse(
        data=ProfileData(
            name=current_user.full_name or current_user.username,
            username=current_user.username,
            email=current_user.email,
            xp=current_user.xp,
            streak=current_streak(current_user, datetime.now(tz).date()),
            current_level=await _level_name(db, current_user),
            target_level=profile.target_level if profile else None,
            study_intention=profile.study_intention if profile else None,
            daily_study_minutes=profile.daily_study_minutes if profile else None,
            member_since=current_user.created_at,
            avatar_url=_avatar_url(current_user),
        )
    )


@router.get("/me/progress", response_model=ProgressResponse)
async def get_progress(db: DbSession, current_user: CurrentUser) -> ProgressResponse:
    """
    Every level with the learner's completion per skill: the single source for the curriculum
    pentagon, the dashboard's total progress and which level each skill page shows.
    """
    levels = await progress.progress(db, current_user)
    unlocked = [entry for entry in levels if entry.unlocked]
    current = unlocked[-1].level.id if unlocked else None
    return ProgressResponse(
        data=ProgressData(
            current_level_id=current,
            levels=[
                LevelProgressRead(
                    id=entry.level.id,
                    name=entry.level.name,
                    sort_order=entry.level.sort_order,
                    unlocked=entry.unlocked,
                    current=entry.level.id == current,
                    percent=entry.percent,
                    skills=[
                        SkillCompletionRead(
                            skill=skill.skill,
                            completed=skill.completed,
                            total=skill.total,
                            percent=skill.percent,
                        )
                        for skill in entry.skills
                    ],
                )
                for entry in levels
            ],
        )
    )
