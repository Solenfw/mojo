"""
Listening practice: an audio file with multiple-choice questions and a fill-in task (a short form or
notes with blanks), graded together. The script can be downloaded once the learner has a score.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Identity, Integer, Numeric, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base

if TYPE_CHECKING:
    from app.models.course import Lesson
    from app.models.user import User


class ListeningExercise(Base):
    __tablename__ = "listening_exercise"

    id: Mapped[int] = mapped_column(Identity(start=1), primary_key=True)
    content_key: Mapped[str | None] = mapped_column(String(200), unique=True)  # stable key from server/content
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lesson.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    audio_url: Mapped[str] = mapped_column(String(500), nullable=False)  # a path under MEDIA_BASE_URL
    script_url: Mapped[str | None] = mapped_column(String(500))  # the script (e.g. a PDF), offered after the attempt
    # The questions and the fill-in task with their answer key: app.schemas.listening.ListeningContent.
    content: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    xp_reward: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("10"))
    sort_order: Mapped[int | None] = mapped_column(Integer)

    lesson: Mapped[Lesson] = relationship()


class ListeningExerciseAttempt(Base):
    __tablename__ = "listening_exercise_attempt"

    id: Mapped[int] = mapped_column(Identity(start=1), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"), nullable=False, index=True)
    exercise_id: Mapped[int] = mapped_column(ForeignKey("listening_exercise.id"), nullable=False)
    score: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    xp_earned: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    user: Mapped[User] = relationship()
    exercise: Mapped[ListeningExercise] = relationship()
