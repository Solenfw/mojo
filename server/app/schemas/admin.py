"""The admin portal: usage overview, learner management and a summary of the imported content."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import Field

from app.schemas.base import ApiResponse, CamelModel
from app.schemas.user import DailyActivity, ProgressData, Role


class AdminDailyActivity(CamelModel):
    day: date  # UTC day
    active_learners: int  # learners who finished at least one practice that day
    practices: int
    xp: int


class AdminLevelCount(CamelModel):
    level_id: int
    level: str  # "N5" ... "N1"
    learners: int  # learners currently at this level
    lessons: int


class AdminOverviewData(CamelModel):
    learners: int  # accounts with the learner role, disabled ones included
    admins: int
    disabled: int
    new_this_week: int  # learners who registered in the last 7 days
    active_today: int
    active_this_week: int
    practices_today: int
    activity: list[AdminDailyActivity]  # the last 7 UTC days, oldest first
    levels: list[AdminLevelCount]  # lowest level first


class AdminOverviewResponse(ApiResponse[AdminOverviewData]):
    pass


class AdminUserSummary(CamelModel):
    id: int
    username: str
    email: str
    full_name: str | None = None
    role: Role
    level: str | None = None
    xp: int
    streak: int  # as of today: 0 once a day has been missed
    last_login_at: datetime | None = None
    created_at: datetime
    disabled: bool
    avatar_url: str | None = None  # null: the default picture


class AdminUserListData(CamelModel):
    items: list[AdminUserSummary]
    total: int  # matching accounts across every page
    page: int
    page_size: int


class AdminUserListResponse(ApiResponse[AdminUserListData]):
    pass


class AdminUserDetail(AdminUserSummary):
    is_onboarded: bool
    level_id: int | None = None
    target_level: str | None = None
    study_intention: str | None = None
    daily_study_minutes: int | None = None
    last_activity_date: date | None = None
    disabled_at: datetime | None = None
    active_sessions: int  # devices currently signed in
    activity: list[DailyActivity]  # XP per UTC day, the last 7 days, oldest first
    progress: ProgressData


class AdminUserDetailResponse(ApiResponse[AdminUserDetail]):
    pass


class UpdateUserRequest(CamelModel):
    """Fields left out, or null, stay as they are. Admins can't change their own role or disable themselves."""

    role: Role | None = None
    level_id: int | None = Field(default=None, gt=0)
    disabled: bool | None = None


class AdminContentCourse(CamelModel):
    id: int
    title: str
    lessons: int
    vocabulary: int
    kanji: int
    reading: int
    dialogues: int
    listening: int
    writing: int


class AdminContentLevel(CamelModel):
    id: int
    name: str
    courses: list[AdminContentCourse]  # in curriculum order


class AdminContentData(CamelModel):
    levels: list[AdminContentLevel]  # lowest level first


class AdminContentResponse(ApiResponse[AdminContentData]):
    pass
