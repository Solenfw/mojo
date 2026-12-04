from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import Field, field_validator

from app.schemas.base import ApiResponse, CamelModel
from app.schemas.lookup import SkillCode
from app.schemas.onboarding import DailyStudyMinutes, StudyReason, TargetLevel

Role = Literal["learner", "admin"]


class UserRead(CamelModel):
    id: int
    username: str
    email: str
    full_name: str | None = None
    is_onboarded: bool
    role: Role
    current_level_id: int | None = None
    last_login_at: datetime | None = None
    xp: int
    streak: int
    gems: int
    hearts: int
    hearts_last_updated: datetime | None = None
    last_activity_date: date | None = None
    avatar_url: str | None = None  # the uploaded picture; null: show the default one
    has_password: bool = True  # false: signs in with Google only, so there's no password to change


class UpdateAccountRequest(CamelModel):
    full_name: str = Field(min_length=2, max_length=100)

    @field_validator("full_name", mode="before")
    @classmethod
    def _strip(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class DashboardUser(CamelModel):
    name: str
    xp: int
    streak: int
    level: str | None = None  # ProficiencyLevel.name; null until onboarded
    avatar_url: str | None = None  # null: show the default picture


class DailyActivity(CamelModel):
    day: date
    xp: int


class SkillProgress(CamelModel):
    skill: SkillCode
    xp: int


class DashboardData(CamelModel):
    user: DashboardUser
    activity: list[DailyActivity]  # last 7 days, oldest first
    skills: list[SkillProgress]


class DashboardResponse(ApiResponse[DashboardData]):
    pass


class DailyPractice(CamelModel):
    day: date
    practices: int  # finished practices that day (vocabulary: one per ten cards reviewed)


class ProfileData(CamelModel):
    name: str
    username: str
    email: str
    xp: int
    streak: int
    current_level: str | None = None
    target_level: str | None = None
    study_intention: str | None = None
    daily_study_minutes: int | None = None
    daily_practice_goal: int | None = None  # practices per day, from daily_study_minutes
    week: list[DailyPractice] = []  # the last 7 local days, oldest first
    member_since: datetime
    avatar_url: str | None = None  # null: show the default picture


class ProfileResponse(ApiResponse[ProfileData]):
    pass


class UpdateProfileRequest(CamelModel):
    """Change learning goals (the onboarding answers). Fields left out, or null, stay as they are."""

    study_reason: StudyReason | None = None
    target_level: TargetLevel | None = None
    daily_study_minutes: DailyStudyMinutes | None = None


class SkillCompletionRead(CamelModel):
    skill: SkillCode
    completed: int  # practice items passed at least once
    total: int  # practice items at this level; 0 means the skill has no content here yet
    percent: int  # 0-100, rounded down


class LevelProgressRead(CamelModel):
    id: int
    name: str  # "N5" ... "N1"
    sort_order: int
    unlocked: bool  # at or below the learner's level
    current: bool
    percent: int  # mean of the five skill percentages
    skills: list[SkillCompletionRead]  # always all five, in SkillCode order


class ProgressData(CamelModel):
    current_level_id: int | None = None  # null only when no levels exist
    levels: list[LevelProgressRead]  # every level, lowest first


class ProgressResponse(ApiResponse[ProgressData]):
    pass
