"""The signed-in user: account, dashboard summary, learning profile and level progress."""

from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter, Response, status
from sqlalchemy import Date, cast, func, select

from app.api.deps import AccessClaims, CurrentUser, DbSession, LocalTimezone
from app.api.errors import invalid
from app.models import ActivityLog, LearnerProfile, ProficiencyLevel, Skill, User
from app.schemas import (
    ChangePasswordRequest,
    DailyActivity,
    DailyPractice,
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
    UpdateAccountRequest,
    UpdateProfileRequest,
    UserRead,
)
from app.services import auth as auth_service
from app.services import goals, progress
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


@router.patch("/me", response_model=UserRead)
async def update_me(
    payload: UpdateAccountRequest, db: DbSession, current_user: CurrentUser, tz: LocalTimezone
) -> UserRead:
    """Change account details the learner may edit themselves (for now, their display name)."""
    current_user.full_name = payload.full_name
    await db.commit()
    return await read_users_me(current_user, tz)


@router.post("/me/password", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
async def change_password(
    payload: ChangePasswordRequest, db: DbSession, current_user: CurrentUser, claims: AccessClaims
) -> Response:
    """Change the password; this device stays signed in and every other one is signed out."""
    if payload.new_password == payload.current_password:
        raise invalid("The new password must be different from the current one.")
    try:
        await auth_service.change_password(
            db,
            current_user,
            current_password=payload.current_password,
            new_password=payload.new_password,
            keep_session_id=claims.session_id,
        )
    except auth_service.InvalidCredentialsError:
        # 400, not 401: the session is fine, only the confirmation was wrong (a 401 would make the client sign out).
        raise invalid("Your current password is incorrect.") from None
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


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


async def _profile(db: DbSession, user: User, tz: LocalTimezone) -> ProfileResponse:
    profile = await db.scalar(select(LearnerProfile).where(LearnerProfile.user_id == user.id))
    today = datetime.now(tz).date()
    days = [today - timedelta(days=offset) for offset in reversed(range(ACTIVITY_DAYS))]
    practices = await goals.practices_by_day(db, user, first_day=days[0], tz=tz)
    return ProfileResponse(
        data=ProfileData(
            name=user.full_name or user.username,
            username=user.username,
            email=user.email,
            xp=user.xp,
            streak=current_streak(user, today),
            current_level=await _level_name(db, user),
            target_level=profile.target_level if profile else None,
            study_intention=profile.study_intention if profile else None,
            daily_study_minutes=profile.daily_study_minutes if profile else None,
            daily_practice_goal=goals.daily_goal(profile.daily_study_minutes if profile else None),
            week=[DailyPractice(day=day, practices=practices.get(day, 0)) for day in days],
            member_since=user.created_at,
            avatar_url=_avatar_url(user),
        )
    )


@router.get("/me/profile", response_model=ProfileResponse)
async def get_profile(db: DbSession, current_user: CurrentUser, tz: LocalTimezone) -> ProfileResponse:
    """Account details, learning goals, and practices per day this week against the daily goal."""
    return await _profile(db, current_user, tz)


@router.patch("/me/profile", response_model=ProfileResponse)
async def update_profile(
    payload: UpdateProfileRequest, db: DbSession, current_user: CurrentUser, tz: LocalTimezone
) -> ProfileResponse:
    """Change learning goals: study reason, target level and daily study time."""
    profile = await db.scalar(select(LearnerProfile).where(LearnerProfile.user_id == current_user.id))
    if profile is None:  # skipped onboarding
        profile = LearnerProfile(user_id=current_user.id)
        db.add(profile)
    if payload.study_reason is not None:
        profile.study_intention = payload.study_reason
    if payload.target_level is not None:
        profile.target_level = payload.target_level
    if payload.daily_study_minutes is not None:
        profile.daily_study_minutes = payload.daily_study_minutes
    profile.updated_at = datetime.now(UTC)
    await db.commit()
    return await _profile(db, current_user, tz)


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
