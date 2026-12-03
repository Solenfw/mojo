"""
The admin portal: usage figures, learner accounts and a summary of the imported content. Every route needs
an account with the admin role. Lessons themselves are still managed as files (`make content-import`).
"""

from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Query, status
from sqlalchemy import Date, Select, cast, distinct, func, or_, select
from sqlalchemy.orm import InstrumentedAttribute

from app.api.deps import AdminUser, DbSession
from app.api.errors import invalid, not_found
from app.api.v1.users import avatar_url, progress_data
from app.models import (
    ActivityLog,
    AuthSession,
    Course,
    Dialogue,
    KanjiPractice,
    LearnerProfile,
    Lesson,
    ListeningExercise,
    ProficiencyLevel,
    ReadingPassage,
    User,
    Vocabulary,
    WritingExercise,
)
from app.schemas import (
    AdminContentCourse,
    AdminContentData,
    AdminContentLevel,
    AdminContentResponse,
    AdminDailyActivity,
    AdminLevelCount,
    AdminOverviewData,
    AdminOverviewResponse,
    AdminUserDetail,
    AdminUserDetailResponse,
    AdminUserListData,
    AdminUserListResponse,
    AdminUserSummary,
    DailyActivity,
    ErrorResponse,
    UpdateUserRequest,
)
from app.services import admin as admin_service
from app.services import progress
from app.services.admin import SelfChangeError
from app.services.gamification import current_streak

FORBIDDEN_RESPONSE: dict[int | str, dict[str, Any]] = {status.HTTP_403_FORBIDDEN: {"model": ErrorResponse}}
router = APIRouter(prefix="/admin", tags=["admin"], responses=FORBIDDEN_RESPONSE)

DAYS = 7


def _utc_day(column: InstrumentedAttribute[datetime]) -> Any:
    return cast(func.timezone("UTC", column), Date)


def _today() -> date:
    return datetime.now(UTC).date()


@router.get("/overview", response_model=AdminOverviewResponse)
async def get_overview(db: DbSession, _: AdminUser) -> AdminOverviewResponse:
    """Accounts, activity over the last week (learners only; admins' own practice is left out) and levels."""
    today = _today()
    first_day = today - timedelta(days=DAYS - 1)
    roles = dict((await db.execute(select(User.role, func.count()).group_by(User.role))).tuples().all())
    disabled = await db.scalar(select(func.count()).where(User.disabled_at.is_not(None))) or 0
    new_this_week = (
        await db.scalar(
            select(func.count()).where(
                User.role == "learner", User.created_at >= datetime.now(UTC) - timedelta(days=DAYS)
            )
        )
        or 0
    )

    day = _utc_day(ActivityLog.created_at)
    learner_activity = (
        select(ActivityLog.user_id)
        .join(User, User.id == ActivityLog.user_id)
        .where(User.role == "learner", day >= first_day)
    )
    per_day = {
        row.day: row
        for row in await db.execute(
            learner_activity.with_only_columns(
                day.label("day"),
                func.count(distinct(ActivityLog.user_id)).label("learners"),
                func.count().label("practices"),
                func.coalesce(func.sum(ActivityLog.xp_earned), 0).label("xp"),
            ).group_by(day)
        )
    }
    active_this_week = (
        await db.scalar(learner_activity.with_only_columns(func.count(distinct(ActivityLog.user_id)))) or 0
    )
    activity = [
        AdminDailyActivity(
            day=first_day + timedelta(days=offset),
            active_learners=row.learners if (row := per_day.get(first_day + timedelta(days=offset))) else 0,
            practices=row.practices if row else 0,
            xp=row.xp if row else 0,
        )
        for offset in range(DAYS)
    ]

    learners_per_level = dict(
        (
            await db.execute(
                select(User.current_level_id, func.count())
                .where(User.role == "learner", User.current_level_id.is_not(None))
                .group_by(User.current_level_id)
            )
        )
        .tuples()
        .all()
    )
    lessons_per_level = dict(
        (
            await db.execute(
                select(Course.level_id, func.count(Lesson.id))
                .join(Lesson, Lesson.course_id == Course.id)
                .group_by(Course.level_id)
            )
        )
        .tuples()
        .all()
    )
    levels = await db.scalars(select(ProficiencyLevel).order_by(ProficiencyLevel.sort_order))

    return AdminOverviewResponse(
        data=AdminOverviewData(
            learners=roles.get("learner", 0),
            admins=roles.get("admin", 0),
            disabled=disabled,
            new_this_week=new_this_week,
            active_today=activity[-1].active_learners,
            active_this_week=active_this_week,
            practices_today=activity[-1].practices,
            activity=activity,
            levels=[
                AdminLevelCount(
                    level_id=level.id,
                    level=level.name,
                    learners=learners_per_level.get(level.id, 0),
                    lessons=lessons_per_level.get(level.id, 0),
                )
                for level in levels
            ],
        )
    )


def _summary(user: User, level: str | None) -> AdminUserSummary:
    return AdminUserSummary(
        id=user.id,
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        role="admin" if user.role == "admin" else "learner",
        level=level,
        xp=user.xp,
        streak=current_streak(user, _today()),
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        disabled=user.disabled_at is not None,
        avatar_url=avatar_url(user),
    )


def _users() -> Select[tuple[User, str]]:  # the level name is None for an account without a level
    return select(User, ProficiencyLevel.name).outerjoin(ProficiencyLevel, ProficiencyLevel.id == User.current_level_id)


@router.get("/users", response_model=AdminUserListResponse)
async def list_users(
    db: DbSession,
    _: AdminUser,
    search: Annotated[str | None, Query(max_length=100, description="part of a name, username or email")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(alias="pageSize", ge=1, le=100)] = 20,
) -> AdminUserListResponse:
    """Every account (learners and admins), newest first."""
    query = _users()
    if search and search.strip():
        pattern = "%" + search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        query = query.where(
            or_(
                User.username.ilike(pattern, escape="\\"),
                User.email.ilike(pattern, escape="\\"),
                User.full_name.ilike(pattern, escape="\\"),
            )
        )
    total = await db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = await db.execute(
        query.order_by(User.created_at.desc(), User.id.desc()).offset((page - 1) * page_size).limit(page_size)
    )
    return AdminUserListResponse(
        data=AdminUserListData(
            items=[_summary(user, level) for user, level in rows.tuples()], total=total, page=page, page_size=page_size
        )
    )


async def _detail(db: DbSession, user_id: int) -> AdminUserDetail:
    row = (await db.execute(_users().where(User.id == user_id))).tuples().first()
    if row is None:
        raise not_found("User not found.")
    user, level = row
    profile = await db.scalar(select(LearnerProfile).where(LearnerProfile.user_id == user.id))
    active_sessions = await db.scalar(
        select(func.count()).where(
            AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None), AuthSession.expires_at > func.now()
        )
    )
    first_day = _today() - timedelta(days=DAYS - 1)
    day = _utc_day(ActivityLog.created_at)
    xp_by_day = {
        row.day: row.xp
        for row in await db.execute(
            select(day.label("day"), func.sum(ActivityLog.xp_earned).label("xp"))
            .where(ActivityLog.user_id == user.id, day >= first_day)
            .group_by(day)
        )
    }
    return AdminUserDetail(
        **_summary(user, level).model_dump(),
        is_onboarded=user.is_onboarded,
        level_id=user.current_level_id,
        target_level=profile.target_level if profile else None,
        study_intention=profile.study_intention if profile else None,
        daily_study_minutes=profile.daily_study_minutes if profile else None,
        last_activity_date=user.last_activity_date,
        disabled_at=user.disabled_at,
        active_sessions=active_sessions or 0,
        activity=[
            DailyActivity(
                day=first_day + timedelta(days=offset), xp=xp_by_day.get(first_day + timedelta(days=offset), 0)
            )
            for offset in range(DAYS)
        ],
        progress=progress_data(await progress.progress(db, user)),
    )


@router.get("/users/{user_id}", response_model=AdminUserDetailResponse)
async def get_user(user_id: int, db: DbSession, _: AdminUser) -> AdminUserDetailResponse:
    """One account: learning goals, sessions, last week's XP and progress at every level."""
    return AdminUserDetailResponse(data=await _detail(db, user_id))


@router.patch("/users/{user_id}", response_model=AdminUserDetailResponse)
async def update_user(
    user_id: int, payload: UpdateUserRequest, db: DbSession, admin: AdminUser
) -> AdminUserDetailResponse:
    """Change an account's level or role, or disable it (signing it out everywhere) and enable it again."""
    user = await db.get(User, user_id)
    if user is None:
        raise not_found("User not found.")
    try:
        await admin_service.update_user(
            db, admin, user, role=payload.role, level_id=payload.level_id, disabled=payload.disabled
        )
    except SelfChangeError:
        raise invalid("You can't change your own role or disable your own account.") from None
    except progress.UnknownLevelError:
        raise invalid("That level doesn't exist.") from None
    await db.commit()
    return AdminUserDetailResponse(data=await _detail(db, user_id))


def _per_course(model: Any) -> Select[tuple[int, int]]:
    return (
        select(Lesson.course_id, func.count(model.id))
        .join(Lesson, Lesson.id == model.lesson_id)
        .group_by(Lesson.course_id)
    )


@router.get("/content", response_model=AdminContentResponse)
async def get_content(db: DbSession, _: AdminUser) -> AdminContentResponse:
    """What has been imported: each level's topics with their lesson and practice counts."""
    counts: dict[str, dict[int, int]] = {}
    for name, query in (
        ("lessons", select(Lesson.course_id, func.count(Lesson.id)).group_by(Lesson.course_id)),
        ("vocabulary", _per_course(Vocabulary)),
        ("kanji", _per_course(KanjiPractice)),
        ("reading", _per_course(ReadingPassage)),
        ("dialogues", _per_course(Dialogue)),
        ("listening", _per_course(ListeningExercise)),
        ("writing", _per_course(WritingExercise)),
    ):
        counts[name] = {course_id: count for course_id, count in (await db.execute(query)).tuples()}

    courses = list(await db.scalars(select(Course).order_by(Course.sort_order, Course.id)))
    levels = await db.scalars(select(ProficiencyLevel).order_by(ProficiencyLevel.sort_order))
    return AdminContentResponse(
        data=AdminContentData(
            levels=[
                AdminContentLevel(
                    id=level.id,
                    name=level.name,
                    courses=[
                        AdminContentCourse(
                            id=course.id,
                            title=course.title,
                            **{name: per_course.get(course.id, 0) for name, per_course in counts.items()},
                        )
                        for course in courses
                        if course.level_id == level.id
                    ],
                )
                for level in levels
            ]
        )
    )
